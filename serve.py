"""Dynamic HTTP server for Marcello's Farm CSA Prototype.

Serves Member views (guarded by a server-side member password) and the
/farm/ dashboard, live editor, and printable sheets (guarded by a separate
server-side farm password).

Environment variables:
    CSA_DATA_DIR          Directory for week.json, edits.json, archive/ (default: ./data)
    CSA_MEMBER_PASSFILE   File whose first line is the member password (default: "tomat")
    CSA_FARM_PASSFILE     File whose first line is the farm password
                          (falls back to CSA_REFRESH_PASSFILE, then dev default "farm")
    CSA_PORT              Port to bind (default: 8080, or argv[1])
"""

from __future__ import annotations

import hashlib
import hmac
import inspect
import json
import os
import re
import secrets
import subprocess
import sys
import threading
from dataclasses import dataclass
from functools import partial
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from csa.store import APP_STATES, Store
from csa.views import (
    render_farm_all_items,
    render_farm_dashboard,
    render_farm_group,
    render_farm_item,
    render_login,
    render_member_page,
    render_member_waiting,
    render_no_week,
    render_print_all_totals,
    render_print_group_totals,
    render_print_meat_breakdown,
)

MEMBER_COOKIE = "csa_member"
FARM_COOKIE = "csa_farm"
VID_COOKIE = "csa_vid"
PREF_COOKIE = "csa_pref"
PULL_TIMEOUT = 180
_MOBILE_RE = re.compile(r"Mobile|Android|iPhone|iPad|iPod|Windows Phone", re.I)


@dataclass
class AppConfig:
    store: Store
    member_password: str
    farm_password: str
    pull_fn: callable | None = None
    pull_lock: threading.Lock = None

    def __post_init__(self):
        if self.pull_lock is None:
            self.pull_lock = threading.Lock()


def passphrase_ok(given: str, expected: str) -> bool:
    if not given or not expected:
        return False
    return hmac.compare_digest(given.encode("utf-8"), expected.encode("utf-8"))


def _cookie_token(role: str, password: str) -> str:
    return hmac.new(
        f"csa-proto-v2:{role}".encode("utf-8"),
        password.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _safe_next(raw: str, default: str = "/") -> str:
    if raw and raw.startswith("/") and not raw.startswith("//"):
        return raw
    return default


def _read_passfile(env_names: tuple[str, ...], default: str) -> tuple[str, bool]:
    for name in env_names:
        val = os.environ.get(name, "").strip()
        if not val:
            continue
        path = Path(val)
        if not path.is_file():
            raise SystemExit(f"Passphrase file not found ({name}): {path}")
        lines = path.read_text(encoding="utf-8").splitlines()
        secret = lines[0].strip() if lines else ""
        if not secret:
            raise SystemExit(f"Passphrase file is empty ({name}): {path}")
        return secret, False
    return default, True


def make_pull_fn(checkout: Path, store: Store):
    """Return a callable that pulls the Google Sheet via tools/pull.py and imports it."""
    def _pull(mode: str = "new_week"):
        xlsx = checkout / "DEV_CSA_lista.xlsx"
        py = checkout / "venv" / "bin" / "python3"
        executable = str(py) if py.is_file() else sys.executable
        completed = subprocess.run(
            [executable, str(checkout / "tools" / "pull.py"), "", str(xlsx)],
            cwd=checkout,
            capture_output=True,
            text=True,
            timeout=PULL_TIMEOUT,
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "Pull failed.").strip()
            raise RuntimeError(detail)
        if mode == "merge":
            store.import_xlsx(
                xlsx,
                archive_existing=True,
                clear_member_edits=False,
                clear_farm_edits=False,
            )
            return f"Synced {xlsx.name} (kept app orders)."
        store.import_xlsx(
            xlsx,
            archive_existing=True,
            clear_member_edits=True,
            clear_farm_edits=True,
        )
        return f"Pulled and imported {xlsx.name}."
    return _pull


def _call_pull_fn(pull_fn, mode: str = "new_week") -> str:
    sig = inspect.signature(pull_fn)
    if len(sig.parameters) == 0:
        return pull_fn()
    return pull_fn(mode)


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, config: AppConfig, **kwargs):
        self.config = config
        super().__init__(*args, **kwargs)

    # ---------- Auth helpers ----------

    def _cookies(self) -> SimpleCookie:
        c = SimpleCookie()
        raw = self.headers.get("Cookie", "")
        if raw:
            c.load(raw)
        return c

    def _is_farm(self) -> bool:
        c = self._cookies()
        m = c.get(FARM_COOKIE)
        if not m:
            return False
        expected = _cookie_token("farm", self.config.farm_password)
        return hmac.compare_digest(m.value, expected)

    def _is_member(self) -> bool:
        if self._is_farm():
            return True
        c = self._cookies()
        m = c.get(MEMBER_COOKIE)
        if not m:
            return False
        expected = _cookie_token("member", self.config.member_password)
        return hmac.compare_digest(m.value, expected)

    def _visitor_id(self) -> tuple[str, list[tuple[str, str]]]:
        """Return (vid, extra_headers) setting an anonymous visitor cookie if absent."""
        c = self._cookies()
        m = c.get(VID_COOKIE)
        if m and m.value and re.fullmatch(r"[0-9a-f]{8,32}", m.value):
            return m.value, []
        vid = secrets.token_hex(8)
        cookie = f"{VID_COOKIE}={vid}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax"
        return vid, [("Set-Cookie", cookie)]

    def _device_type(self) -> str:
        ua = self.headers.get("User-Agent", "")
        return "mobile" if _MOBILE_RE.search(ua) else "desktop"

    def _read_pref(self) -> tuple[str, str]:
        c = self._cookies()
        m = c.get(PREF_COOKIE)
        if not m or not m.value:
            return "", ""
        raw = unquote(m.value)
        if "|" in raw:
            g, f = raw.split("|", 1)
            return g, f
        return raw, ""

    def _pref_cookie_header(self, group_slug: str, family_slug: str) -> tuple[str, str]:
        val = quote(f"{group_slug}|{family_slug}", safe="")
        return ("Set-Cookie", f"{PREF_COOKIE}={val}; Path=/; Max-Age=31536000; SameSite=Lax")

    # ---------- Response helpers ----------

    def _send_html(self, status: int, body: str, headers: list[tuple[str, str]] | None = None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or ()):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, payload: dict):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, location: str, headers: list[tuple[str, str]] | None = None):
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or ()):
            self.send_header(k, v)
        self.end_headers()

    def _read_body(self, limit: int = 65536) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return b""
        if length <= 0 or length > limit:
            return b""
        return self.rfile.read(length)

    def _read_form(self) -> dict[str, str]:
        raw = self._read_body().decode("utf-8", errors="replace")
        parsed = parse_qs(raw, keep_blank_values=True)
        return {k: v[0] for k, v in parsed.items()}

    # ---------- Routing ----------

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query, keep_blank_values=True)

        # Public login pages
        if path == "/login":
            nxt = _safe_next(qs.get("next", ["/"])[0], "/")
            self._send_html(200, render_login("/login", "Marcello's Farm CSA", "Member login", next_path=nxt))
            return
        if path == "/farm/login":
            nxt = _safe_next(qs.get("next", ["/farm/"])[0], "/farm/")
            self._send_html(200, render_login("/farm/login", "Farm Dashboard", "Farm admin login", next_path=nxt))
            return

        # Farm routes
        if path == "/farm" or path.startswith("/farm/"):
            if not self._is_farm():
                self._redirect(f"/farm/login?next={quote(self.path, safe='/?=&')}")
                return
            self._handle_farm_get(path, qs)
            return

        # Member routes
        if not self._is_member():
            self._redirect(f"/login?next={quote(self.path, safe='/?=&')}")
            return
        self._handle_member_get(path, qs)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/login":
            form = self._read_form()
            nxt = _safe_next(form.get("next", "/"), "/")
            if passphrase_ok(form.get("password", ""), self.config.member_password):
                tok = _cookie_token("member", self.config.member_password)
                cookie = f"{MEMBER_COOKIE}={tok}; Path=/; HttpOnly; SameSite=Lax"
                self._redirect(nxt, [("Set-Cookie", cookie)])
            else:
                self._send_html(
                    403,
                    render_login("/login", "Marcello's Farm CSA", "Member login", error="Fel lösenord.", next_path=nxt),
                )
            return

        if path == "/logout":
            cookie = f"{MEMBER_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
            self._redirect("/login", [("Set-Cookie", cookie)])
            return

        if path == "/farm/login":
            form = self._read_form()
            nxt = _safe_next(form.get("next", "/farm/"), "/farm/")
            if passphrase_ok(form.get("password", ""), self.config.farm_password):
                tok = _cookie_token("farm", self.config.farm_password)
                cookie = f"{FARM_COOKIE}={tok}; Path=/; HttpOnly; SameSite=Lax"
                self._redirect(nxt, [("Set-Cookie", cookie)])
            else:
                self._send_html(
                    403,
                    render_login("/farm/login", "Farm Dashboard", "Farm admin login", error="Fel lösenord.", next_path=nxt),
                )
            return

        if path == "/farm/logout":
            cookie = f"{FARM_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
            self._redirect("/farm/login", [("Set-Cookie", cookie)])
            return

        if path == "/api/order":
            if not self._is_member():
                self._send_json(403, {"error": "Member login required"})
                return
            self._handle_member_api_order()
            return

        if path == "/farm/api/edit":
            if not self._is_farm():
                self._send_json(403, {"error": "Farm login required"})
                return
            self._handle_farm_api_edit()
            return

        if path == "/farm/state":
            if not self._is_farm():
                self._redirect("/farm/login?next=/farm/")
                return
            self._handle_farm_state()
            return

        if path == "/farm/messages":
            if not self._is_farm():
                self._redirect("/farm/login?next=/farm/")
                return
            self._handle_farm_messages()
            return

        if path == "/farm/refresh":
            if not self._is_farm():
                self._redirect("/farm/login?next=/farm/")
                return
            self._handle_farm_refresh()
            return

        self.send_error(404)

    # ---------- Member handlers ----------

    def _handle_member_get(self, path: str, qs: dict):
        eff = self.config.store.effective()
        is_farm = self._is_farm()
        state_doc = self.config.store.load_state()
        app_state = state_doc["state"]
        vid, extra_headers = self._visitor_id()

        clean = path.rstrip("/") or "/"
        # Legacy path redirects (or block when waiting for regular members)
        parts = [unquote(p) for p in clean.strip("/").split("/")] if clean != "/" else []
        if len(parts) == 3 and parts[0] == "families":
            if app_state == "waiting" and not is_farm:
                self._redirect("/", extra_headers)
                return
            g_slug = parts[1]
            f_slug = parts[2].removesuffix(".html")
            self._redirect(f"/?group={quote(g_slug, safe='')}&family={quote(f_slug, safe='')}", extra_headers)
            return
        if len(parts) == 2 and parts[0] == "groups":
            if app_state == "waiting" and not is_farm:
                self._redirect("/", extra_headers)
                return
            g_slug = parts[1].removesuffix(".html")
            self._redirect(f"/?group={quote(g_slug, safe='')}&view=totals", extra_headers)
            return

        if clean not in ("/", "/index.html"):
            self.send_error(404)
            return

        self.config.store.log_event(
            "view",
            role="farm" if is_farm else "member",
            vid=vid,
            device=self._device_type(),
            state=app_state,
            path="/",
        )

        if app_state == "waiting" and not is_farm:
            self._send_html(200, render_member_waiting(state_doc["waiting_message"], is_farm=False), extra_headers)
            return

        if eff is None:
            self._send_html(200, render_no_week(is_farm), extra_headers)
            return

        saved_group, saved_family = self._read_pref()
        has_group_param = "group" in qs
        has_family_param = "family" in qs

        if has_group_param:
            sel_group = qs.get("group", [""])[0]
            if has_family_param:
                sel_family = qs.get("family", [""])[0]
            elif sel_group == saved_group:
                sel_family = saved_family
            else:
                sel_family = ""
        else:
            sel_group = saved_group
            sel_family = qs.get("family", [saved_family])[0] if has_family_param else saved_family

        # Validate group & family against current week
        valid_group = next((g for g in eff.groups if g["slug"] == sel_group), None)
        if valid_group is None:
            sel_group = ""
            sel_family = ""
        else:
            valid_fam = next((f for f in valid_group["families"] if f["slug"] == sel_family), None)
            if valid_fam is None:
                sel_family = ""

        if has_group_param or has_family_param:
            extra_headers.append(self._pref_cookie_header(sel_group, sel_family))

        view_mode = qs.get("view", [""])[0]
        if view_mode != "totals" or not sel_group:
            view_mode = "family"

        html_body = render_member_page(
            eff,
            state_doc=state_doc,
            selected_group=sel_group,
            selected_family=sel_family,
            view_mode=view_mode,
            is_farm=is_farm,
        )
        self._send_html(200, html_body, extra_headers)

    def _handle_member_api_order(self):
        state_doc = self.config.store.load_state()
        if state_doc["state"] != "open":
            self._send_json(403, {"error": "Ordering is currently closed"})
            return

        raw = self._read_body()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._send_json(400, {"error": "Invalid JSON"})
            return

        group = payload.get("group", "")
        family = payload.get("family", "")
        item = payload.get("item", "")
        try:
            result = self.config.store.set_member_edit(
                group,
                family,
                item,
                payload.get("amount", ""),
                payload.get("note", None),
            )
        except KeyError:
            self._send_json(404, {"error": "Unknown group, family, or item"})
            return
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return

        vid, _ = self._visitor_id()
        self.config.store.log_event(
            "member_edit",
            role="farm" if self._is_farm() else "member",
            vid=vid,
            device=self._device_type(),
            state=state_doc["state"],
        )
        self._send_json(200, result)

    # ---------- Farm handlers ----------

    def _handle_farm_get(self, path: str, qs: dict):
        eff = self.config.store.effective()
        state_doc = self.config.store.load_state()
        clean = path.rstrip("/")
        flash = qs.get("msg", [""])[0]
        vid, extra_headers = self._visitor_id()

        if clean == "/farm":
            self.config.store.log_event(
                "view",
                role="farm",
                vid=vid,
                device=self._device_type(),
                state=state_doc["state"],
                path="/farm/",
            )
            analytics = self.config.store.analytics_summary(state_doc.get("state_changed_at", ""))
            self._send_html(
                200,
                render_farm_dashboard(
                    eff,
                    state_doc=state_doc,
                    analytics=analytics,
                    flash=flash,
                    can_pull=self.config.pull_fn is not None,
                ),
                extra_headers,
            )
            return

        if eff is None:
            self._redirect("/farm/", extra_headers)
            return

        if clean == "/farm/items":
            cat = eff.catalog()
            if cat:
                self._redirect(f'/farm/item/{quote(cat[0]["slug"], safe="")}', extra_headers)
            else:
                self._redirect("/farm/", extra_headers)
            return

        if clean == "/farm/groups":
            if eff.groups:
                self._redirect(f'/farm/group/{quote(eff.groups[0]["slug"], safe="")}', extra_headers)
            else:
                self._redirect("/farm/", extra_headers)
            return

        if clean == "/farm/all-items":
            band = qs.get("band", ["all"])[0]
            self._send_html(200, render_farm_all_items(eff, band_filter=band), extra_headers)
            return

        if clean == "/farm/print/all-totals":
            self._send_html(200, render_print_all_totals(eff), extra_headers)
            return
        if clean == "/farm/print/group-totals":
            self._send_html(200, render_print_group_totals(eff), extra_headers)
            return
        if clean == "/farm/print/meat-breakdown":
            self._send_html(200, render_print_meat_breakdown(eff), extra_headers)
            return

        parts = [unquote(p) for p in clean.strip("/").split("/")]
        if len(parts) == 3 and parts[0] == "farm" and parts[1] == "item":
            page = render_farm_item(eff, parts[2])
            if page is None:
                self.send_error(404)
            else:
                self._send_html(200, page, extra_headers)
            return
        if len(parts) == 3 and parts[0] == "farm" and parts[1] == "group":
            band = qs.get("band", ["all"])[0]
            page = render_farm_group(eff, parts[2], band_filter=band)
            if page is None:
                self.send_error(404)
            else:
                self._send_html(200, page, extra_headers)
            return

        self.send_error(404)

    def _handle_farm_state(self):
        form = self._read_form()
        new_state = form.get("state", "").strip()
        sync_mode = form.get("sync", "no").strip()
        if new_state not in APP_STATES:
            self._redirect("/farm/?msg=" + quote(f"Invalid state: {new_state}"))
            return

        notes = []
        if sync_mode in ("new_week", "merge"):
            if self.config.pull_fn is None:
                self._redirect("/farm/?msg=" + quote("Pull is not configured."))
                return
            if not self.config.pull_lock.acquire(blocking=False):
                self._redirect("/farm/?msg=" + quote("A pull is already running."))
                return
            try:
                notes.append(str(_call_pull_fn(self.config.pull_fn, sync_mode)))
            except Exception as exc:
                self._redirect("/farm/?msg=" + quote(f"Sync failed (state unchanged): {exc}"))
                return
            finally:
                self.config.pull_lock.release()

        self.config.store.set_state(new_state)
        notes.append(f"State set to {new_state.capitalize()}.")
        self._redirect("/farm/?msg=" + quote(" ".join(notes)))

    def _handle_farm_messages(self):
        form = self._read_form()
        waiting_msg = form.get("waiting_message", "")
        open_msg = form.get("open_message", "")
        self.config.store.set_messages(waiting_msg, open_msg)
        self._redirect("/farm/?msg=" + quote("Messages saved."))

    def _handle_farm_api_edit(self):
        raw = self._read_body()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._send_json(400, {"error": "Invalid JSON"})
            return

        group = payload.get("group", "")
        family = payload.get("family", "")
        item = payload.get("item", "")
        try:
            if payload.get("clear"):
                result = self.config.store.clear_edit(group, family, item)
            else:
                result = self.config.store.set_edit(
                    group,
                    family,
                    item,
                    payload.get("amount", ""),
                    payload.get("note", None),
                )
        except KeyError:
            self._send_json(404, {"error": "Unknown group, family, or item"})
            return
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        self._send_json(200, result)

    def _handle_farm_refresh(self):
        if self.config.pull_fn is None:
            self._redirect("/farm/?msg=" + quote("Pull is not configured."))
            return
        form = self._read_form()
        mode = form.get("mode", "new_week").strip()
        if mode not in ("new_week", "merge"):
            mode = "new_week"
        if not self.config.pull_lock.acquire(blocking=False):
            self._redirect("/farm/?msg=" + quote("A pull is already running."))
            return
        try:
            msg = _call_pull_fn(self.config.pull_fn, mode)
        except Exception as exc:
            msg = f"Pull failed: {exc}"
        finally:
            self.config.pull_lock.release()
        self._redirect("/farm/?msg=" + quote(str(msg)))


def serve(config: AppConfig, port: int = 8080, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    handler = partial(Handler, config=config)
    return ThreadingHTTPServer((host, port), handler)


def main(argv: list[str]):
    checkout = Path(__file__).resolve().parent
    port = int(argv[1]) if len(argv) > 1 else int(os.environ.get("CSA_PORT", "8080"))
    data_dir = Path(os.environ.get("CSA_DATA_DIR", str(checkout / "data")))
    store = Store(data_dir)

    # Bootstrap from local DEV_CSA_lista.xlsx if no week has been imported yet
    default_xlsx = checkout / "DEV_CSA_lista.xlsx"
    if not store.has_week() and default_xlsx.is_file():
        store.import_xlsx(default_xlsx, archive_existing=False)
        print(f"Bootstrapped initial week from {default_xlsx.name}", flush=True)

    member_pw, member_default = _read_passfile(("CSA_MEMBER_PASSFILE",), "tomat")
    farm_pw, farm_default = _read_passfile(("CSA_FARM_PASSFILE", "CSA_REFRESH_PASSFILE"), "farm")
    if member_default:
        print("Warning: using default dev member password (set CSA_MEMBER_PASSFILE in production)", flush=True)
    if farm_default:
        print("Warning: using default dev farm password (set CSA_FARM_PASSFILE in production)", flush=True)

    config = AppConfig(
        store=store,
        member_password=member_pw,
        farm_password=farm_pw,
        pull_fn=make_pull_fn(checkout, store),
    )
    server = serve(config, port=port)
    bound_host, bound_port = server.server_address
    print(f"Serving CSA Prototype on http://{bound_host}:{bound_port} (data: {data_dir})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main(sys.argv)
