"""Structure of the order list, checked against a tiny workbook."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook

from csa.bands import split_sections
from csa.read import read_week


def _save(workbook):
    directory = TemporaryDirectory()
    path = Path(directory.name) / "week.xlsx"
    workbook.save(path)
    return directory, path


def _group(workbook, title, families, rows):
    if workbook.sheetnames == ["Sheet"] and workbook["Sheet"]["A2"].value is None:
        sheet = workbook["Sheet"]
        sheet.title = title
    else:
        sheet = workbook.create_sheet(title)
    sheet["A2"] = "öppen"
    sheet["B2"] = "Total"
    for index, name in enumerate(families):
        sheet.cell(2, 3 + index * 2, name)
        sheet.cell(2, 4 + index * 2, "text")
    for row_index, row in enumerate(rows, start=3):
        for column, value in enumerate(row, start=1):
            if value is not None:
                sheet.cell(row_index, column, value)
    return sheet


class ReadStructureTest(unittest.TestCase):
    def test_families_are_amount_and_note_pairs(self):
        workbook = Workbook()
        _group(
            workbook,
            'grupp "Annica"',
            ["Andreas", "Annica"],
            [
                ["Morot", 3, 2, "tvätta", 1, None],
                ["Mejeri", None],
                ["Köttfärs", 2, 2, None, None, None],
                ["Små Plantor", None],
            ],
        )
        directory, path = _save(workbook)
        try:
            week = read_week(path)
        finally:
            directory.cleanup()

        group = week.groups[0]
        self.assertEqual(group.clean_name, "Annica")
        self.assertEqual(group.families, ("Andreas", "Annica"))
        morot = group.items[0]
        self.assertEqual(morot.name, "Morot")
        self.assertEqual(morot.amounts, (2, 1))
        self.assertEqual(morot.notes, ("tvätta", None))

    def test_empty_data_row_becomes_section_notice(self):
        notice = "Detta är en lång notis till gruppen"
        workbook = Workbook()
        _group(
            workbook,
            "Grupp Maria",
            ["A"],
            [
                ["Grönsaker", None],
                ["Morot", 1, 1],
                [notice, None],
                ["Mejeri", None],
                ["Små Plantor", None],
                ["Slut för säsongen", None],
            ],
        )
        directory, path = _save(workbook)
        try:
            sections = {s["key"]: s for s in split_sections(read_week(path).groups[0].items)}
        finally:
            directory.cleanup()

        self.assertEqual([i.name for i in sections["veggies"]["items"]], ["Morot"])
        self.assertEqual(sections["veggies"]["notices"], [notice])
        self.assertEqual(sections["plants"]["items"], [])
        self.assertEqual(sections["plants"]["notices"], ["Slut för säsongen"])

    def test_a_formula_keeps_a_row_even_when_the_total_is_blank(self):
        workbook = Workbook()
        _group(
            workbook,
            "Grupp Maria",
            ["A"],
            [
                ["Pumpa", "=SUM(C3:C3)", None],
                ["Mejeri", None],
            ],
        )
        directory, path = _save(workbook)
        try:
            sections = {s["key"]: s for s in split_sections(read_week(path).groups[0].items)}
        finally:
            directory.cleanup()

        self.assertEqual(len(sections["veggies"]["items"]), 1)
        pumpa = sections["veggies"]["items"][0]
        self.assertEqual(pumpa.name, "Pumpa")
        self.assertTrue(pumpa.has_total_formula)
        self.assertIsNone(pumpa.total)


if __name__ == "__main__":
    unittest.main()
