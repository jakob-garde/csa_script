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
        self.pull_calls = 0

        def _fake_pull():
            self.pull_calls += 1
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

        # Member family page shows both base (2) and actual (1)
        status, _, fam_body = self._req("GET", "/families/group_annica/andreas", headers=hdrs)
        self.assertEqual(status, 200)
        self.assertIn(b"base-strike\">2", fam_body)
        self.assertIn(b"actual-val\">1", fam_body)
        self.assertIn(b"bara 1 kvar", fam_body)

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

        # Meat Breakdown shows Köttfärs & Entrecote, not Morot/Yoghurt
        status, _, meat_body = self._req("GET", "/farm/print/meat-breakdown", headers=hdrs)
        self.assertIn("Köttfärs 1kg".encode("utf-8"), meat_body)
        self.assertIn(b"Entrecote", meat_body)
        self.assertNotIn(b"Morot", meat_body)
        self.assertNotIn(b"Yoghurt", meat_body)

        # Refresh pulls new week and resets edits
        status, rhdrs, _ = self._req("POST", "/farm/refresh", headers=hdrs)
        self.assertEqual(status, 303)
        self.assertEqual(self.pull_calls, 1)
        self.assertEqual(self.store.effective().edit_count, 0)


if __name__ == "__main__":
    unittest.main()
