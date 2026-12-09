import unittest
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from openpyxl import Workbook
from capacity.verify_context import col, count, header_date, sheet_cells


class IndependentContextTests(unittest.TestCase):
    def test_excel_coordinates(self):
        self.assertEqual([col(i) for i in (1,26,27,52,53,1767)],["A","Z","AA","AZ","BA","BOY"])

    def test_calendar_representations(self):
        self.assertEqual(header_date("Monday 24-Nov-25"),"2025-11-24")
        self.assertEqual(header_date(str((date(2025,11,24)-date(1899,12,30)).days)),"2025-11-24")

    def test_counts_distinguish_zero_and_suppression(self):
        self.assertEqual(count("0"),0)
        self.assertEqual(count("12.0"),12)
        self.assertIsNone(count("[c]"))
        self.assertIsNone(count(None))
        with self.assertRaises(ValueError):
            count("1.5")
        with self.assertRaises(ValueError):
            count("-2")

    def test_direct_workbook_cells(self):
        with TemporaryDirectory() as root:
            path=Path(root)/"test.xlsx"
            wb=Workbook()
            ws=wb.active
            ws.title="Context"
            ws["A1"]="provider"
            ws["B2"]=datetime(2025,11,24)
            ws["C3"]=0
            ws["D4"]="[c]"
            wb.save(path)
            values=sheet_cells(path,"Context")
            self.assertEqual(values["A1"],"provider")
            self.assertEqual(header_date(values["B2"]),"2025-11-24")
            self.assertEqual(count(values["C3"]),0)
            self.assertIsNone(count(values["D4"]))
            self.assertNotIn("E5",values)
            with self.assertRaises(ValueError):
                sheet_cells(path,"Missing")
