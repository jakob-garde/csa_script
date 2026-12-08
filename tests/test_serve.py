"""End-to-end HTTP tests for server-side auth, /farm/ editor, API, and printouts."""

import json
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from csa.store import Store
from serve import AppConfig, passphrase_ok, serve
from tests.test_store import _make_workbook


class PassphraseTest(unittest.TestCase):
    def test_matching_passphrase_is_accepted(self):
        self.assertTrue(passphrase_ok("tomat-refresh", "tomat-refresh"))

    def test_wrong_or_empty_passphrase_is_refused(self):
        self.assertFalse(passphrase_ok("nope", "tomat-refresh"))
        self.assertFalse(passphrase_ok("", "tomat-refresh"))


class PrototypeServerTest(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        root = Path(self._tmp.name)
        self.xlsx = root / "week.xlsx"
        _make_workbook(self.xlsx)
        self.store = Store(root / "data")
        self.store.import_xlsx(self.xlsx)
        self.pull_calls = []

        def _fake_pull(mode="new_week"):
            self.pull_calls.append(mode)
            if mode == "merge":
                self.store.import_xlsx(self.xlsx, archive_existing=True, clear_member_edits=False, clear_farm_edits=False)
                return "Merged test week."
            self.store.import_xlsx(self.xlsx, archive_existing=True)
            return "Pulled test week."

        config = AppConfig(
            store=self.store,
            member_password="tomat",
            farm_password="bonde",
            pull_fn=_fake_pull,
        )
        self.httpd = serve(config, port=0, host="127.0.0.1")
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self._tmp.cleanup()

    def _req(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        data = resp.read()
        hdrs = dict(resp.getheaders())
        conn.close()
        return resp.status, hdrs, data

    def _login(self, path, password):
        body = urlencode({"password": password, "next": "/farm/" if "farm" in path else "/"})
        status, hdrs, data = self._req(
            "POST",
            path,
            body=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        cookie = hdrs.get("Set-Cookie", "").split(";", 1)[0]
        return status, cookie, data

    def test_member_and_farm_auth_separation(self):
        # Unauthenticated redirects to /login and /farm/login
        status, hdrs, _ = self._req("GET", "/")
        self.assertEqual(status, 303)
        self.assertTrue(hdrs["Location"].startswith("/login"))

        status, hdrs, _ = self._req("GET", "/farm/")
        self.assertEqual(status, 303)
        self.assertTrue(hdrs["Location"].startswith("/farm/login"))

        # Wrong password rejected
        status, _, _ = self._login("/login", "wrong")
        self.assertEqual(status, 403)

        # Member login works for member pages, NOT for /farm/
        status, member_cookie, _ = self._login("/login", "tomat")
        self.assertEqual(status, 303)
        self.assertIn("csa_member=", member_cookie)

        status, _, body = self._req("GET", "/", headers={"Cookie": member_cookie})
        self.assertEqual(status, 200)
        self.assertIn(b"Group Annica", body)
        self.assertNotIn(b"tomat", body)  # password is NOT baked into HTML!

        status, hdrs, _ = self._req("GET", "/farm/", headers={"Cookie": member_cookie})
        self.assertEqual(status, 303)
        self.assertTrue(hdrs["Location"].startswith("/farm/login"))

        status, _, _ = self._req(
            "POST",
            "/farm/api/edit",
            body=b"{}",
            headers={"Cookie": member_cookie, "Content-Type": "application/json"},
        )
        self.assertEqual(status, 403)

    def test_farm_edit_updates_member_page_and_printouts(self):
        status, farm_cookie, _ = self._login("/farm/login", "bonde")
        self.assertEqual(status, 303)
        hdrs = {"Cookie": farm_cookie}

        # /farm/items and /farm/groups redirects work even with Swedish characters
        status, rhdrs, _ = self._req("GET", "/farm/items", headers=hdrs)
        self.assertEqual(status, 303)
        status, _, redirected_item = self._req("GET", rhdrs["Location"], headers=hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"Total:", redirected_item)

        # All Items view renders all items sequentially
        status, _, all_items_page = self._req("GET", "/farm/all-items", headers=hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"Morot", all_items_page)
        self.assertIn(b"Yoghurt", all_items_page)
        self.assertIn(b"show-all-toggle", all_items_page)

        # Farm dashboard & editors load
        status, _, dash = self._req("GET", "/farm/", headers=hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"Picking List", dash)
        self.assertIn(b"Meat Breakdown", dash)

        status, _, item_page = self._req("GET", "/farm/item/morot", headers=hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"Total: 9", item_page)
        self.assertIn(b"GroupTotal: 5", item_page)

        status, _, group_page = self._req("GET", "/farm/group/group_annica", headers=hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"GroupTotal: 5", group_page)

        # Edit Andreas's Morot from 2 -> 1 via API
        payload = json.dumps({
            "group": "group_annica",
            "family": "andreas",
            "item": "Morot",
            "amount": "1",
            "note": "bara 1 kvar",
        }).encode("utf-8")
        status, _, resp_body = self._req(
            "POST",
            "/farm/api/edit",
            body=payload,
            headers={**hdrs, "Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        data = json.loads(resp_body.decode("utf-8"))
        self.assertEqual(data["group_total"], "4")
        self.assertEqual(data["all_total"], "8")

        # Member family page on / shows both base (2) and actual (1), plus Visa alla checkbox
        status, _, fam_body = self._req("GET", "/?group=group_annica&family=andreas", headers=hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"base-strike\">2", fam_body)
        self.assertIn(b"actual-val\">1", fam_body)
        self.assertIn(b"bara 1 kvar", fam_body)
        self.assertIn(b"Visa alla", fam_body)
        self.assertIn(b"Grupptotaler", fam_body)

        # Legacy /families/... path redirects cleanly to /?group=...&family=...
        status, rhdrs, _ = self._req("GET", "/families/group_annica/andreas", headers=hdrs)
        self.assertEqual(status, 303)
        self.assertEqual(rhdrs["Location"], "/?group=group_annica&family=andreas")

        # All 3 printable sheets render cleanly
        for path, expected in [
            ("/farm/print/all-totals", b"Picking List"),
            ("/farm/print/group-totals", b"Group Totals"),
            ("/farm/print/meat-breakdown", b"Meat Breakdown"),
        ]:
            status, _, pbody = self._req("GET", path, headers=hdrs)
            self.assertEqual(status, 200, path)
            self.assertIn(expected, pbody)
            self.assertIn(b"@media print", pbody)

        # Group Totals displays all items always (even 0-order items like Entrecote in Maria if present, or Yoghurt)
        status, _, gt_body = self._req("GET", "/farm/print/group-totals", headers=hdrs)
        self.assertIn(b"Morot", gt_body)
        self.assertIn(b"Entrecote", gt_body)

        # Meat Breakdown shows all meat items (Köttfärs & Entrecote), not Morot/Yoghurt
        status, _, meat_body = self._req("GET", "/farm/print/meat-breakdown", headers=hdrs)
        self.assertIn("Köttfärs 1kg".encode("utf-8"), meat_body)
        self.assertIn(b"Entrecote", meat_body)
        self.assertNotIn(b"Morot", meat_body)
        self.assertNotIn(b"Yoghurt", meat_body)

        # Refresh pulls new week and resets edits
        status, rhdrs, _ = self._req("POST", "/farm/refresh", headers=hdrs)
        self.assertEqual(status, 303)
        self.assertEqual(self.pull_calls, ["new_week"])
        self.assertEqual(self.store.effective().edit_count, 0)

    def test_app_states_member_ordering_cookie_pref_and_analytics(self):
        _, farm_cookie, _ = self._login("/farm/login", "bonde")
        _, member_cookie, _ = self._login("/login", "tomat")
        farm_hdrs = {"Cookie": farm_cookie, "User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
        member_hdrs = {"Cookie": member_cookie, "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile"}

        # 1. Save custom messages & switch to Waiting
        body = urlencode({"waiting_message": "Kom tillbaka imorgon!", "open_message": "Nu kan ni beställa!"}).encode("utf-8")
        status, _, _ = self._req("POST", "/farm/messages", body=body, headers={**farm_hdrs, "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 303)

        body = urlencode({"state": "waiting", "sync": "no"}).encode("utf-8")
        status, _, _ = self._req("POST", "/farm/state", body=body, headers={**farm_hdrs, "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 303)

        # Regular member sees waiting message, cannot browse
        status, m_resp_hdrs, m_body = self._req("GET", "/", headers=member_hdrs)
        self.assertEqual(status, 200)
        self.assertIn("Kom tillbaka imorgon!".encode("utf-8"), m_body)
        self.assertNotIn(b"V\xc3\xa4lj grupp", m_body)

        # Farm user viewing / during waiting sees waiting message + preview divider + Group menu
        status, _, f_body = self._req("GET", "/", headers=farm_hdrs)
        self.assertEqual(status, 200)
        self.assertIn("Kom tillbaka imorgon!".encode("utf-8"), f_body)
        self.assertIn(b"Farm preview", f_body)
        self.assertIn("Välj grupp".encode("utf-8"), f_body)

        # Ordering API blocked when not open
        order_payload = json.dumps({"group": "group_annica", "family": "andreas", "item": "Morot", "amount": "7", "note": "ny"}).encode("utf-8")
        status, _, _ = self._req("POST", "/api/order", body=order_payload, headers={**member_hdrs, "Content-Type": "application/json"})
        self.assertEqual(status, 403)

        # 2. Transition waiting -> open with sync="new_week"
        body = urlencode({"state": "open", "sync": "new_week"}).encode("utf-8")
        status, _, _ = self._req("POST", "/farm/state", body=body, headers={**farm_hdrs, "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 303)
        self.assertEqual(self.pull_calls, ["new_week"])

        # Member selects Group -> Family; cookie caches preference
        status, resp_hdrs, open_body = self._req("GET", "/?group=group_annica&family=andreas", headers=member_hdrs)
        self.assertEqual(status, 200)
        self.assertIn("Nu kan ni beställa!".encode("utf-8"), open_body)
        self.assertIn(b"member-order-input", open_body)
        self.assertIn("Entrecote".encode("utf-8"), open_body)  # all items visible when open
        # Extract csa_pref cookie from raw headers via a fresh connection or check Set-Cookie
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/?group=group_annica&family=andreas", headers=member_hdrs)
        resp = conn.getresponse()
        resp.read()
        set_cookies = [v.split(";", 1)[0] for k, v in resp.getheaders() if k.lower() == "set-cookie"]
        conn.close()
        pref_cookie = next((c for c in set_cookies if c.startswith("csa_pref=")), "")
        self.assertTrue(pref_cookie)

        # Visiting / with csa_pref cookie lands directly on Andreas's family view
        status, _, cached_body = self._req("GET", "/", headers={**member_hdrs, "Cookie": f"{member_cookie}; {pref_cookie}"})
        self.assertEqual(status, 200)
        self.assertIn(b"Group Annica", cached_body)
        self.assertIn(b"Andreas", cached_body)
        self.assertIn(b"member-order-input", cached_body)

        # Selecting a different group clears family & items view
        status, _, switch_body = self._req("GET", "/?group=group_maria", headers={**member_hdrs, "Cookie": f"{member_cookie}; {pref_cookie}"})
        self.assertEqual(status, 200)
        self.assertNotIn(b'<input class="member-order-input"', switch_body)
        self.assertIn("Välj en familj".encode("utf-8"), switch_body)

        # Returning to "Välj grupp" (/?group=) clears group, family, and cookie
        status, _, reset_body = self._req("GET", "/?group=", headers={**member_hdrs, "Cookie": f"{member_cookie}; {pref_cookie}"})
        self.assertEqual(status, 200)
        self.assertNotIn(b'<input class="member-order-input"', reset_body)
        self.assertIn("Välj din grupp".encode("utf-8"), reset_body)

        # Member edits quantity & note via POST /api/order
        status, _, api_body = self._req("POST", "/api/order", body=order_payload, headers={**member_hdrs, "Content-Type": "application/json"})
        self.assertEqual(status, 200)
        api_data = json.loads(api_body.decode("utf-8"))
        self.assertEqual(api_data["amount"], "7")
        self.assertEqual(api_data["note"], "ny")

        # 3. Transition open -> locked with sync="merge" keeps member edits!
        body = urlencode({"state": "locked", "sync": "merge"}).encode("utf-8")
        status, _, _ = self._req("POST", "/farm/state", body=body, headers={**farm_hdrs, "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 303)
        self.assertEqual(self.pull_calls, ["new_week", "merge"])

        # Locked view shows member's 7 + note "ny" read-only (no editable inputs)
        status, _, locked_body = self._req("GET", "/?group=group_annica&family=andreas", headers=member_hdrs)
        self.assertEqual(status, 200)
        self.assertNotIn(b'<input class="member-order-input"', locked_body)
        self.assertIn(b"Visa alla", locked_body)
        self.assertIn(b"7", locked_body)
        self.assertIn(b"ny", locked_body)

        # 4. Analytics logged mobile device & shows on farm dashboard
        events_text = self.store.events_path.read_text(encoding="utf-8")
        self.assertIn('"device": "mobile"', events_text)
        self.assertIn('"device": "desktop"', events_text)
        status, _, dash_body = self._req("GET", "/farm/", headers=farm_hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"Since [locked]", dash_body)
        self.assertIn(b"All-time views", dash_body)

    def test_malformed_cookie_and_non_object_json_handled_cleanly(self):
        # Malformed Cookie header should redirect to /login instead of 500
        status, hdrs, _ = self._req("GET", "/", headers={"Cookie": "bad[cookie=1; =broken"})
        self.assertEqual(status, 303)
        self.assertTrue(hdrs["Location"].startswith("/login"))

        _, farm_cookie, _ = self._login("/farm/login", "bonde")
        status, _, body = self._req(
            "POST",
            "/farm/api/edit",
            body=b"[]",
            headers={"Cookie": farm_cookie, "Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertIn(b"JSON object required", body)


if __name__ == "__main__":
    unittest.main()
