"""Tests for the two-layer Store, 4-band section splitting, and printouts."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook

from csa.store import Store


def _make_workbook(path: Path) -> None:
    wb = Workbook()
    s1 = wb.active
    s1.title = 'grupp "Annica"'
    s1["A1"] = "Hos Annica, torsdag."
    s1["A2"] = "öppen"
    s1["B2"] = "Total"
    s1["C2"], s1["D2"] = "Andreas", "text"
    s1["E2"], s1["F2"] = "Bodil", "text"
    rows1 = [
        ["Grönsaker", None],
        ["Morot", "=SUM(C4:E4)", 2, "tvätta", 3, None],
        ["Mejeri", None],
        ["Yoghurt", "=SUM(C6:E6)", 1, None, None, None],
        ["Nötkött", None],
        ["Köttfärs 1kg", "=SUM(C8:E8)", 2, "gärna mager", 1, None],
        ["Entrecote", "=SUM(C9:E9)", None, None, 1, None],
        ["Små Plantor", None],
        ["Slut för säsongen.", None],
    ]
    for r_idx, row in enumerate(rows1, start=3):
        for c_idx, val in enumerate(row, start=1):
            if val is not None:
                s1.cell(r_idx, c_idx, val)

    s2 = wb.create_sheet("Grupp Maria")
    s2["A2"] = "öppen"
    s2["B2"] = "Total"
    s2["C2"], s2["D2"] = "Calle", "text"
    rows2 = [
        ["Grönsaker", None],
        ["Morot", "=SUM(C4:C4)", 4, None],
        ["Mejeri", None],
        ["Yoghurt", "=SUM(C6:C6)", 2, None],
        ["Nötkött", None],
        ["Köttfärs 1kg", "=SUM(C8:C8)", 3, None],
        ["Små Plantor", None],
        ["Slut för säsongen.", None],
    ]
    for r_idx, row in enumerate(rows2, start=3):
        for c_idx, val in enumerate(row, start=1):
            if val is not None:
                s2.cell(r_idx, c_idx, val)

    wb.save(path)


class StoreTest(unittest.TestCase):
    def test_four_bands_and_totals(self):
        with TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "week.xlsx"
            _make_workbook(xlsx)
            store = Store(Path(tmp) / "data")
            store.import_xlsx(xlsx)

            eff = store.effective()
            self.assertIsNotNone(eff)
            cat = {c["name"]: c for c in eff.catalog()}
            self.assertEqual(cat["Morot"]["band_key"], "veggies")
            self.assertEqual(cat["Morot"]["all_total"], "9")
            self.assertEqual(cat["Yoghurt"]["band_key"], "dairy")
            self.assertEqual(cat["Yoghurt"]["all_total"], "3")
            self.assertEqual(cat["Köttfärs 1kg"]["band_key"], "meat")
            self.assertEqual(cat["Köttfärs 1kg"]["all_total"], "6")

    def test_edits_retain_base_and_recompute_totals(self):
        with TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "week.xlsx"
            _make_workbook(xlsx)
            store = Store(Path(tmp) / "data")
            store.import_xlsx(xlsx)

            res = store.set_edit("group_annica", "andreas", "Morot", "1", "bara 1 kvar")
            self.assertTrue(res["edited"])
            self.assertEqual(res["base_amount"], "2")
            self.assertEqual(res["amount"], "1")
            self.assertEqual(res["group_total"], "4")
            self.assertEqual(res["base_group_total"], "5")
            self.assertEqual(res["all_total"], "8")
            self.assertEqual(res["base_all_total"], "9")

            # Family view retains base and shows actual
            eff = store.effective()
            fam = eff.family_view("group_annica", "andreas")
            morot = fam["sections"][0]["rows"][0]
            self.assertEqual(morot["base_amount"], "2")
            self.assertEqual(morot["amount"], "1")
            self.assertEqual(morot["note"], "bara 1 kvar")
            self.assertTrue(morot["edited"])

            # Clearing edit restores base and removes edit entry
            cleared = store.clear_edit("group_annica", "andreas", "Morot")
            self.assertFalse(cleared["edited"])
            self.assertEqual(cleared["group_total"], "5")
            self.assertEqual(cleared["all_total"], "9")
            self.assertEqual(cleared["edit_count"], 0)

    def test_meat_breakdown_only_includes_meat_band(self):
        with TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "week.xlsx"
            _make_workbook(xlsx)
            store = Store(Path(tmp) / "data")
            store.import_xlsx(xlsx)

            pages = store.effective().meat_breakdown_print()
            annica = pages[0]
            self.assertEqual(annica["group_heading"], "Group Annica")
            fam_names = [f["family_name"] for f in annica["families"]]
            self.assertEqual(fam_names, ["Andreas", "Bodil"])
            andreas_items = [line["item"] for line in annica["families"][0]["lines"]]
            self.assertEqual(andreas_items, ["Köttfärs 1kg"])
            bodil_items = [line["item"] for line in annica["families"][1]["lines"]]
            self.assertEqual(bodil_items, ["Köttfärs 1kg", "Entrecote"])

    def test_reimport_archives_previous_week_and_edits(self):
        with TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "week.xlsx"
            _make_workbook(xlsx)
            store = Store(Path(tmp) / "data")
            store.import_xlsx(xlsx)
            store.set_edit("group_annica", "andreas", "Morot", "0")
            self.assertEqual(store.effective().edit_count, 1)

            store.import_xlsx(xlsx, archive_existing=True)
            self.assertEqual(store.effective().edit_count, 0)
            archives = list((Path(tmp) / "data" / "archive").iterdir())
            self.assertEqual(len(archives), 1)
            self.assertTrue((archives[0] / "week.json").is_file())
            self.assertTrue((archives[0] / "edits.json").is_file())


if __name__ == "__main__":
    unittest.main()
