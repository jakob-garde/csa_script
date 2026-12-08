"""Three-layer weekly data store: immutable sheet snapshot, member edits, and farm edits,
plus app state and lightweight anonymized analytics."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from csa.bands import SECTION_HEADERS, split_sections
from csa.read import read_week
from csa.show import show

_BAND_ORDER = [key for key, _label, _header in SECTION_HEADERS]
_BAND_LABELS = {key: label for key, label, _header in SECTION_HEADERS}

APP_STATES = ("waiting", "open", "locked")
DEFAULT_WAITING_MESSAGE = "Veckans beställningslista förbereds. Kom tillbaka snart!"
DEFAULT_OPEN_MESSAGE = "Beställningslistan är öppen! Fyll i eller ändra dina beställningar nedan."


def slugify(text: str) -> str:
    one_line = re.sub(r"\s+", " ", str(text).replace("\n", " ")).strip()
    ascii_text = (
        unicodedata.normalize("NFKD", one_line)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    s = ascii_text.lower().replace("&", "-")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "item"


def _unique_slug(base: str, used: set[str]) -> str:
    if base not in used:
        used.add(base)
        return base
    n = 2
    while f"{base}-{n}" in used:
        n += 1
    chosen = f"{base}-{n}"
    used.add(chosen)
    return chosen


def parse_number(value) -> float:
    if value is None or value == "" or isinstance(value, bool):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def fmt_total(value: float, zero_blank: bool = False) -> str:
    if abs(value) < 1e-9:
        return "" if zero_blank else "0"
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def edit_key(group_slug: str, family_slug: str, item_name: str) -> str:
    return f"{group_slug}::{family_slug}::{item_name}"


def _now_str() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def week_to_dict(week, source_name: str = "") -> dict:
    """Convert a parsed csa.model.Week into a JSON-serializable base snapshot."""
    groups_out = []
    used_group_slugs: set[str] = set()
    item_slug_by_name: dict[str, str] = {}
    used_item_slugs: set[str] = set()

    for group in week.groups:
        g_slug = _unique_slug("group_" + slugify(group.clean_name), used_group_slugs)
        used_fam_slugs: set[str] = set()
        families = []
        for raw_fam in group.families:
            fam_name = re.sub(r"\s+", " ", str(raw_fam).replace("\n", " ")).strip()
            f_slug = _unique_slug(slugify(fam_name or "family"), used_fam_slugs)
            families.append({"slug": f_slug, "name": fam_name or f_slug})

        sections_out = []
        for sec in split_sections(group.items):
            items_out = []
            for item in sec["items"]:
                if item.name not in item_slug_by_name:
                    short_base = slugify(item.name.split(".")[0][:48])
                    item_slug_by_name[item.name] = _unique_slug(short_base, used_item_slugs)
                orders = {}
                for idx, fam in enumerate(families):
                    amt = item.amounts[idx] if idx < len(item.amounts) else None
                    note = item.notes[idx] if idx < len(item.notes) else None
                    amt_s = show(amt)
                    note_s = show(note)
                    if amt_s != "" or note_s != "":
                        orders[fam["slug"]] = {"amount": amt_s, "note": note_s}
                items_out.append({
                    "name": item.name,
                    "slug": item_slug_by_name[item.name],
                    "has_total_formula": bool(item.has_total_formula),
                    "sheet_total": show(item.total),
                    "orders": orders,
                })
            sections_out.append({
                "key": sec["key"],
                "label": sec["label"],
                "notices": list(sec["notices"]),
                "items": items_out,
            })

        groups_out.append({
            "slug": g_slug,
            "name": group.name,
            "clean_name": group.clean_name.strip(),
            "heading": group.heading,
            "note": group.note,
            "families": families,
            "sections": sections_out,
        })

    return {
        "version": 1,
        "pulled_at": _now_str(),
        "source": source_name,
        "groups": groups_out,
    }


class Store:
    """Thread-safe persistence for sheet snapshot, member edits, farm edits, state, and analytics."""

    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.week_path = self.data_dir / "week.json"
        self.member_edits_path = self.data_dir / "member_edits.json"
        self.edits_path = self.data_dir / "edits.json"
        self.state_path = self.data_dir / "state.json"
        self.events_path = self.data_dir / "events.jsonl"
        self.archive_dir = self.data_dir / "archive"
        self._lock = threading.Lock()
        self._json_cache: dict[Path, tuple[tuple[int, int], dict]] = {}
        self._eff_cache: tuple[dict, dict, dict, EffectiveWeek] | None = None

    def _read_json_cached_unlocked(self, path: Path) -> dict | None:
        # Returned dicts are shared cache entries (and back the shared
        # EffectiveWeek handed to all request threads). Treat them as read-only:
        # copy before modifying, then persist via _write_json_cached_unlocked.
        try:
            st = path.stat()
        except OSError:
            self._json_cache.pop(path, None)
            return None
        sig = (st.st_mtime_ns, st.st_size)
        cached = self._json_cache.get(path)
        if cached is not None and cached[0] == sig:
            return cached[1]
        data = json.loads(path.read_text(encoding="utf-8"))
        self._json_cache[path] = (sig, data)
        return data

    def _write_json_cached_unlocked(self, path: Path, data: dict) -> None:
        _atomic_write_json(path, data)
        st = path.stat()
        self._json_cache[path] = ((st.st_mtime_ns, st.st_size), data)

    def _load_layers_unlocked(self) -> tuple[dict | None, dict, dict]:
        week = self._read_json_cached_unlocked(self.week_path)
        if week is None:
            return None, {}, {}
        member_doc = self._read_json_cached_unlocked(self.member_edits_path)
        member_edits = member_doc.get("edits", {}) if member_doc else {}
        edits_doc = self._read_json_cached_unlocked(self.edits_path)
        edits = edits_doc.get("edits", {}) if edits_doc else {}
        return week, edits, member_edits

    def _effective_unlocked(self, week: dict, edits: dict, member_edits: dict) -> EffectiveWeek:
        if (
            self._eff_cache is not None
            and self._eff_cache[0] is week
            and self._eff_cache[1] is edits
            and self._eff_cache[2] is member_edits
        ):
            return self._eff_cache[3]
        eff = EffectiveWeek(week, edits, member_edits)
        self._eff_cache = (week, edits, member_edits, eff)
        return eff

    def has_week(self) -> bool:
        return self.week_path.is_file()

    # ---------- App State & Messages ----------

    def _default_state(self) -> dict:
        return {
            "version": 1,
            "state": "locked",
            "state_changed_at": "",
            "waiting_message": DEFAULT_WAITING_MESSAGE,
            "open_message": DEFAULT_OPEN_MESSAGE,
        }

    def load_state(self) -> dict:
        with self._lock:
            return self._load_state_unlocked()

    def _load_state_unlocked(self) -> dict:
        base = self._default_state()
        try:
            raw = self._read_json_cached_unlocked(self.state_path)
        except (ValueError, OSError):
            return base
        if not raw:
            return base
        if raw.get("state") in APP_STATES:
            base["state"] = raw["state"]
        base["state_changed_at"] = str(raw.get("state_changed_at", ""))
        if "waiting_message" in raw:
            base["waiting_message"] = str(raw["waiting_message"])
        if "open_message" in raw:
            base["open_message"] = str(raw["open_message"])
        return base

    def set_state(self, new_state: str) -> dict:
        if new_state not in APP_STATES:
            raise ValueError(f"Invalid app state: {new_state}")
        with self._lock:
            doc = self._load_state_unlocked()
            old_state = doc["state"]
            ts = _now_iso()
            doc["state"] = new_state
            doc["state_changed_at"] = ts
            self._write_json_cached_unlocked(self.state_path, doc)
            self._append_event_unlocked({
                "ts": ts,
                "type": "state_change",
                "from": old_state,
                "to": new_state,
            })
            return doc

    def set_messages(self, waiting_message: str, open_message: str) -> dict:
        with self._lock:
            doc = self._load_state_unlocked()
            doc["waiting_message"] = str(waiting_message)
            doc["open_message"] = str(open_message)
            self._write_json_cached_unlocked(self.state_path, doc)
            return doc

    # ---------- Lightweight Anonymized Analytics ----------

    def _append_event_unlocked(self, event: dict) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False) + "\n"
        with self.events_path.open("a", encoding="utf-8") as fh:
            fh.write(line)

    def log_event(self, event_type: str, **fields) -> None:
        ev = {"ts": _now_iso(), "type": event_type, **fields}
        with self._lock:
            self._append_event_unlocked(ev)

    def analytics_summary(self, since_iso: str | None = None) -> dict:
        with self._lock:
            if since_iso is None:
                since_iso = self._load_state_unlocked().get("state_changed_at", "")
            lines = []
            if self.events_path.is_file():
                lines = self.events_path.read_text(encoding="utf-8").splitlines()

        total_member_views = 0
        total_farm_views = 0
        total_member_vids: set[str] = set()
        total_farm_vids: set[str] = set()

        since_member_views = 0
        since_farm_views = 0
        since_member_vids: set[str] = set()
        since_farm_vids: set[str] = set()

        for line in lines:
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            ev_type = ev.get("type")
            if ev_type == "state_change":
                since_member_views = 0
                since_farm_views = 0
                since_member_vids.clear()
                since_farm_vids.clear()
                continue
            if ev_type != "view":
                continue
            role = ev.get("role")
            vid = ev.get("vid") or ""
            ts = ev.get("ts") or ""
            is_since = (not since_iso) or (ts >= since_iso)

            if role == "member":
                total_member_views += 1
                if vid:
                    total_member_vids.add(vid)
                if is_since:
                    since_member_views += 1
                    if vid:
                        since_member_vids.add(vid)
            elif role == "farm":
                total_farm_views += 1
                if vid:
                    total_farm_vids.add(vid)
                if is_since:
                    since_farm_views += 1
                    if vid:
                        since_farm_vids.add(vid)

        return {
            "total": {
                "member_views": total_member_views,
                "member_visitors": len(total_member_vids),
                "farm_views": total_farm_views,
                "farm_visitors": len(total_farm_vids),
            },
            "since_state_change": {
                "member_views": since_member_views,
                "member_visitors": len(since_member_vids),
                "farm_views": since_farm_views,
                "farm_visitors": len(since_farm_vids),
            },
        }

    # ---------- Weekly Data & Three-Layer Edits ----------

    def import_xlsx(
        self,
        xlsx_path: Path | str,
        archive_existing: bool = True,
        clear_member_edits: bool = True,
        clear_farm_edits: bool = True,
    ) -> dict:
        xlsx = Path(xlsx_path)
        week = read_week(xlsx)
        data = week_to_dict(week, source_name=xlsx.name)
        with self._lock:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            if archive_existing and self.week_path.is_file():
                stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
                dest = self.archive_dir / stamp
                n = 2
                while dest.exists():
                    dest = self.archive_dir / f"{stamp}-{n}"
                    n += 1
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.week_path, dest / "week.json")
                if self.member_edits_path.is_file():
                    shutil.copy2(self.member_edits_path, dest / "member_edits.json")
                if self.edits_path.is_file():
                    shutil.copy2(self.edits_path, dest / "edits.json")
            self._write_json_cached_unlocked(self.week_path, data)
            if clear_member_edits or not self.member_edits_path.is_file():
                self._write_json_cached_unlocked(self.member_edits_path, {"version": 1, "edits": {}})
            if clear_farm_edits or not self.edits_path.is_file():
                self._write_json_cached_unlocked(self.edits_path, {"version": 1, "edits": {}})
            self._eff_cache = None
        return data

    def load_raw(self) -> tuple[dict | None, dict, dict]:
        with self._lock:
            return self._load_layers_unlocked()

    def set_member_edit(
        self,
        group_slug: str,
        family_slug: str,
        item_name: str,
        amount: str,
        note: str | None = None,
    ) -> dict:
        """Record a member's order/note change in member_edits.json without mutating week.json."""
        with self._lock:
            week, farm_edits, existing_member_edits = self._load_layers_unlocked()
            if week is None:
                raise ValueError("No week loaded")

            sheet_order = _find_base_order(week, group_slug, family_slug, item_name)
            if sheet_order is None:
                raise KeyError("Unknown group, family, or item")

            member_edits = dict(existing_member_edits)
            sheet_amt = sheet_order["amount"]
            sheet_note = sheet_order["note"]
            key = edit_key(group_slug, family_slug, item_name)
            prev = member_edits.get(key)

            new_amt = str(amount).strip()
            if note is None:
                new_note = prev["note"] if prev is not None else sheet_note
            else:
                new_note = str(note).strip()

            if new_amt == sheet_amt and new_note == sheet_note:
                member_edits.pop(key, None)
            else:
                member_edits[key] = {
                    "group": group_slug,
                    "family": family_slug,
                    "item": item_name,
                    "amount": new_amt,
                    "note": new_note,
                    "updated_at": _now_str(),
                }

            self._write_json_cached_unlocked(self.member_edits_path, {"version": 1, "edits": member_edits})
            view = self._effective_unlocked(week, farm_edits, member_edits)
            g_tot, g_base = view.group_item_totals(group_slug, item_name)
            a_tot, a_base = view.all_item_totals(item_name)
            return {
                "group": group_slug,
                "family": family_slug,
                "item": item_name,
                "amount": new_amt,
                "note": new_note,
                "group_total": fmt_total(g_tot),
                "base_group_total": fmt_total(g_base),
                "all_total": fmt_total(a_tot),
                "base_all_total": fmt_total(a_base),
                "member_edit_count": len(member_edits),
            }

    def _apply_farm_edit_unlocked(
        self,
        group_slug: str,
        family_slug: str,
        item_name: str,
        amount: str | None,
        note: str | None,
        clear: bool = False,
    ) -> dict:
        week, existing_edits, member_edits = self._load_layers_unlocked()
        if week is None:
            raise ValueError("No week loaded")

        sheet_order = _find_base_order(week, group_slug, family_slug, item_name)
        if sheet_order is None:
            raise KeyError("Unknown group, family, or item")

        edits = dict(existing_edits)
        key = edit_key(group_slug, family_slug, item_name)
        med = member_edits.get(key)
        base_amt = med["amount"] if med is not None else sheet_order["amount"]
        base_note = med["note"] if med is not None else sheet_order["note"]
        prev = edits.get(key)

        if clear:
            new_amt, new_note = base_amt, base_note
        else:
            new_amt = str(amount).strip()
            if note is None:
                new_note = prev["note"] if prev is not None else base_note
            else:
                new_note = str(note).strip()

        if new_amt == base_amt and new_note == base_note:
            edits.pop(key, None)
            edited = False
        else:
            edits[key] = {
                "group": group_slug,
                "family": family_slug,
                "item": item_name,
                "amount": new_amt,
                "note": new_note,
                "updated_at": _now_str(),
            }
            edited = True

        self._write_json_cached_unlocked(self.edits_path, {"version": 1, "edits": edits})
        view = self._effective_unlocked(week, edits, member_edits)
        g_tot, g_base = view.group_item_totals(group_slug, item_name)
        a_tot, a_base = view.all_item_totals(item_name)
        return {
            "group": group_slug,
            "family": family_slug,
            "item": item_name,
            "base_amount": base_amt,
            "amount": new_amt,
            "base_note": base_note,
            "note": new_note,
            "edited": edited,
            "group_total": fmt_total(g_tot),
            "base_group_total": fmt_total(g_base),
            "all_total": fmt_total(a_tot),
            "base_all_total": fmt_total(a_base),
            "edit_count": len(edits),
        }

    def set_edit(
        self,
        group_slug: str,
        family_slug: str,
        item_name: str,
        amount: str,
        note: str | None = None,
    ) -> dict:
        with self._lock:
            return self._apply_farm_edit_unlocked(group_slug, family_slug, item_name, amount, note, clear=False)

    def clear_edit(self, group_slug: str, family_slug: str, item_name: str) -> dict:
        with self._lock:
            return self._apply_farm_edit_unlocked(group_slug, family_slug, item_name, None, None, clear=True)

    def effective(self) -> EffectiveWeek | None:
        with self._lock:
            week, edits, member_edits = self._load_layers_unlocked()
            if week is None:
                self._eff_cache = None
                return None
            return self._effective_unlocked(week, edits, member_edits)


def _find_base_order(week: dict, group_slug: str, family_slug: str, item_name: str) -> dict | None:
    for group in week["groups"]:
        if group["slug"] != group_slug:
            continue
        fam_slugs = {f["slug"] for f in group["families"]}
        if family_slug not in fam_slugs:
            return None
        for sec in group["sections"]:
            for item in sec["items"]:
                if item["name"] == item_name:
                    return item["orders"].get(family_slug, {"amount": "", "note": ""})
        return None
    return None


class EffectiveWeek:
    """Computed view combining immutable sheet snapshot, member edits, and farm edits.

    Instances are cached by Store and shared across request threads: never mutate
    an instance or the week/edits dicts it holds.
    """

    def __init__(self, week: dict, edits: dict, member_edits: dict | None = None):
        self.week = week
        self.edits = edits
        self.member_edits = member_edits or {}
        self.pulled_at = week.get("pulled_at", "")
        self.source = week.get("source", "")
        self.groups = week.get("groups", [])
        self.edit_count = len(edits)
        self.member_edit_count = len(self.member_edits)

        self._group_by_slug = {g["slug"]: g for g in self.groups}
        self._item_index: dict[tuple[str, str], dict] = {
            (g["slug"], item["name"]): item
            for g in self.groups
            for sec in g["sections"]
            for item in sec["items"]
        }
        self._catalog = self._build_catalog()
        self._catalog_by_slug = {entry["slug"]: entry for entry in self._catalog}
        self._catalog_by_name = {entry["name"]: entry for entry in self._catalog}

    def _build_catalog(self) -> list[dict]:
        """Ordered unique items across all groups, grouped by band order."""
        by_band: dict[str, list[dict]] = {k: [] for k in _BAND_ORDER}
        seen_names: set[str] = set()
        for group in self.groups:
            for sec in group["sections"]:
                bkey = sec["key"]
                by_band.setdefault(bkey, [])
                for item in sec["items"]:
                    if item["name"] in seen_names:
                        continue
                    seen_names.add(item["name"])
                    by_band[bkey].append({
                        "name": item["name"],
                        "slug": item["slug"],
                        "band_key": bkey,
                        "band_label": _BAND_LABELS.get(bkey, sec["label"]),
                    })
        catalog = []
        for bkey in _BAND_ORDER:
            catalog.extend(by_band.get(bkey, []))
        for bkey, entries in by_band.items():
            if bkey not in _BAND_ORDER:
                catalog.extend(entries)
        return catalog

    def cell(self, group_slug: str, family_slug: str, item_dict: dict) -> dict:
        key = edit_key(group_slug, family_slug, item_dict["name"])
        sheet_base = item_dict["orders"].get(family_slug, {"amount": "", "note": ""})
        med = self.member_edits.get(key)
        base_amt = med["amount"] if med is not None else sheet_base["amount"]
        base_note = med["note"] if med is not None else sheet_base["note"]
        ed = self.edits.get(key)
        if ed is not None:
            return {
                "base_amount": base_amt,
                "amount": ed["amount"],
                "base_note": base_note,
                "note": ed["note"],
                "edited": True,
                "updated_at": ed.get("updated_at", ""),
            }
        return {
            "base_amount": base_amt,
            "amount": base_amt,
            "base_note": base_note,
            "note": base_note,
            "edited": False,
            "updated_at": med.get("updated_at", "") if med is not None else "",
        }

    def _find_group_item(self, group: dict, item_name: str) -> dict | None:
        return self._item_index.get((group["slug"], item_name))

    def group_item_totals(self, group_slug: str, item_name: str) -> tuple[float, float]:
        group = self._group_by_slug.get(group_slug)
        if not group:
            return 0.0, 0.0
        item = self._find_group_item(group, item_name)
        if not item:
            return 0.0, 0.0
        eff = 0.0
        base = 0.0
        for fam in group["families"]:
            c = self.cell(group_slug, fam["slug"], item)
            eff += parse_number(c["amount"])
            base += parse_number(c["base_amount"])
        return eff, base

    def all_item_totals(self, item_name: str) -> tuple[float, float]:
        eff = 0.0
        base = 0.0
        for group in self.groups:
            ge, gb = self.group_item_totals(group["slug"], item_name)
            eff += ge
            base += gb
        return eff, base

    def catalog(self) -> list[dict]:
        """All unique items with their AllTotal and BaseAllTotal."""
        result = []
        for entry in self._catalog:
            eff, base = self.all_item_totals(entry["name"])
            result.append({
                **entry,
                "all_total": fmt_total(eff),
                "base_all_total": fmt_total(base),
                "changed": abs(eff - base) > 1e-9,
            })
        return result

    def item_view(self, item_slug: str) -> dict | None:
        meta = self._catalog_by_slug.get(item_slug)
        if not meta:
            return None
        item_name = meta["name"]
        all_eff, all_base = self.all_item_totals(item_name)
        group_blocks = []
        for group in self.groups:
            item = self._find_group_item(group, item_name)
            if item is None:
                continue
            g_eff, g_base = self.group_item_totals(group["slug"], item_name)
            rows = []
            for fam in group["families"]:
                c = self.cell(group["slug"], fam["slug"], item)
                has_activity = bool(
                    c["amount"] or c["base_amount"] or c["note"] or c["base_note"] or c["edited"]
                )
                rows.append({
                    "family_slug": fam["slug"],
                    "family_name": fam["name"],
                    "has_activity": has_activity,
                    **c,
                })
            group_blocks.append({
                "group_slug": group["slug"],
                "group_heading": group["heading"],
                "group_total": fmt_total(g_eff),
                "base_group_total": fmt_total(g_base),
                "changed": abs(g_eff - g_base) > 1e-9,
                "rows": rows,
            })
        return {
            **meta,
            "all_total": fmt_total(all_eff),
            "base_all_total": fmt_total(all_base),
            "changed": abs(all_eff - all_base) > 1e-9,
            "groups": group_blocks,
        }

    def group_view(self, group_slug: str, band_filter: str | None = None) -> dict | None:
        group = self._group_by_slug.get(group_slug)
        if not group:
            return None
        sections_out = []
        for sec in group["sections"]:
            if band_filter and band_filter != "all" and sec["key"] != band_filter:
                continue
            items_out = []
            for item in sec["items"]:
                g_eff, g_base = self.group_item_totals(group_slug, item["name"])
                a_eff, a_base = self.all_item_totals(item["name"])
                rows = []
                for fam in group["families"]:
                    c = self.cell(group_slug, fam["slug"], item)
                    has_activity = bool(
                        c["amount"] or c["base_amount"] or c["note"] or c["base_note"] or c["edited"]
                    )
                    rows.append({
                        "family_slug": fam["slug"],
                        "family_name": fam["name"],
                        "has_activity": has_activity,
                        **c,
                    })
                items_out.append({
                    "name": item["name"],
                    "slug": item["slug"],
                    "group_total": fmt_total(g_eff),
                    "base_group_total": fmt_total(g_base),
                    "all_total": fmt_total(a_eff),
                    "base_all_total": fmt_total(a_base),
                    "changed": abs(g_eff - g_base) > 1e-9,
                    "rows": rows,
                })
            sections_out.append({
                "key": sec["key"],
                "label": _BAND_LABELS.get(sec["key"], sec["label"]),
                "notices": sec["notices"],
                "items": items_out,
            })
        return {
            "group_slug": group["slug"],
            "group_heading": group["heading"],
            "note": group["note"],
            "families": group["families"],
            "sections": sections_out,
        }

    def family_view(self, group_slug: str, family_slug: str) -> dict | None:
        group = self._group_by_slug.get(group_slug)
        if not group:
            return None
        fam = next((f for f in group["families"] if f["slug"] == family_slug), None)
        if not fam:
            return None
        sections = []
        any_orders = False
        for sec in group["sections"]:
            if not sec["items"]:
                continue
            rows = []
            sec_has_activity = False
            for item in sec["items"]:
                c = self.cell(group_slug, family_slug, item)
                has_activity = bool(
                    c["amount"] or c["base_amount"] or c["note"] or c["base_note"] or c["edited"]
                )
                if has_activity:
                    sec_has_activity = True
                    any_orders = True
                rows.append({"name": item["name"], "has_activity": has_activity, **c})
            sections.append({
                "key": sec["key"],
                "label": _BAND_LABELS.get(sec["key"], sec["label"]),
                "has_activity": sec_has_activity,
                "rows": rows,
            })
        return {
            "group_slug": group["slug"],
            "group_heading": group["heading"],
            "family_slug": fam["slug"],
            "family_name": fam["name"],
            "note": group["note"],
            "has_orders": any_orders,
            "sections": sections,
        }

    def all_totals_print(self) -> list[dict]:
        """Printable AllTotal / Harvest List grouped by band."""
        bands = []
        for bkey in _BAND_ORDER:
            entries = [e for e in self._catalog if e["band_key"] == bkey]
            if not entries:
                continue
            rows = []
            for entry in entries:
                a_eff, a_base = self.all_item_totals(entry["name"])
                per_group = []
                for g in self.groups:
                    ge, gb = self.group_item_totals(g["slug"], entry["name"])
                    per_group.append({
                        "total": fmt_total(ge, zero_blank=True),
                        "base_total": fmt_total(gb, zero_blank=True),
                        "changed": abs(ge - gb) > 1e-9,
                    })
                rows.append({
                    "name": entry["name"],
                    "all_total": fmt_total(a_eff, zero_blank=True),
                    "base_all_total": fmt_total(a_base, zero_blank=True),
                    "changed": abs(a_eff - a_base) > 1e-9,
                    "per_group": per_group,
                })
            bands.append({
                "key": bkey,
                "label": _BAND_LABELS.get(bkey, bkey),
                "rows": rows,
            })
        return bands

    def group_totals_print(self) -> list[dict]:
        """Printable Group Totals: one page per group with effective GroupTotal."""
        pages = []
        for group in self.groups:
            sections = []
            for sec in group["sections"]:
                if not sec["items"]:
                    continue
                rows = []
                for item in sec["items"]:
                    ge, gb = self.group_item_totals(group["slug"], item["name"])
                    rows.append({
                        "name": item["name"],
                        "total": fmt_total(ge, zero_blank=True),
                        "base_total": fmt_total(gb, zero_blank=True),
                        "changed": abs(ge - gb) > 1e-9,
                    })
                sections.append({"key": sec["key"], "label": _BAND_LABELS.get(sec["key"], sec["label"]), "rows": rows})
            pages.append({
                "group_slug": group["slug"],
                "group_heading": group["heading"],
                "note": group["note"],
                "sections": sections,
            })
        return pages

    def meat_breakdown_print(self) -> list[dict]:
        """Printable Meat Breakdown: per group, all meat items (always) + per-family breakdown."""
        pages = []
        for group in self.groups:
            meat_sec = next((s for s in group["sections"] if s["key"] == "meat"), None)
            notices = list(meat_sec["notices"]) if meat_sec else []
            meat_items = meat_sec["items"] if meat_sec else []
            items_out = []
            for item in meat_items:
                ge, gb = self.group_item_totals(group["slug"], item["name"])
                orders = []
                for fam in group["families"]:
                    c = self.cell(group["slug"], fam["slug"], item)
                    if c["amount"] or c["base_amount"] or c["note"] or c["edited"]:
                        orders.append({
                            "family_slug": fam["slug"],
                            "family_name": fam["name"],
                            **c,
                        })
                items_out.append({
                    "name": item["name"],
                    "total": fmt_total(ge, zero_blank=True),
                    "base_total": fmt_total(gb, zero_blank=True),
                    "changed": abs(ge - gb) > 1e-9,
                    "orders": orders,
                })
            family_entries = []
            for fam in group["families"]:
                lines = []
                for item in meat_items:
                    c = self.cell(group["slug"], fam["slug"], item)
                    if c["amount"] or c["base_amount"] or c["note"] or c["edited"]:
                        lines.append({"item": item["name"], **c})
                if lines:
                    family_entries.append({
                        "family_slug": fam["slug"],
                        "family_name": fam["name"],
                        "lines": lines,
                    })
            pages.append({
                "group_slug": group["slug"],
                "group_heading": group["heading"],
                "notices": notices,
                "has_meat_items": bool(meat_items),
                "items": items_out,
                "families": family_entries,
            })
        return pages
