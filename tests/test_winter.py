import unittest
from datetime import date, timedelta
from openpyxl import Workbook
from capacity.winter import DATES, extract_sheet, bed_metric, retrospective, cell_count, parse_date

class WinterTests(unittest.TestCase):
    def fixture(self):
        wb=Workbook();ws=wb.active
        ws.append(["title"])
        h=["Region","Code","Name"];m=["Region","Code","Name"];v=["Region","R01","Example"]
        for d in DATES:
            h.extend([date.fromisoformat(d),None,None])
            m.extend(["Adult G&A Beds Open","Adult G&A beds unavailable to non-covid admissions “void”","Adult G&A beds occ'd"])
            v.extend([100,0,95])
        ws.append(h);ws.append(m);ws.append(v)
        return wb,ws
    def test_realistic_merged_dates(self):
        wb,ws=self.fixture()
        try:
            data,a=extract_sheet(ws,{"R01":"Example"},bed_metric,("open","occupied"))
            self.assertEqual(len(data),126)
            self.assertEqual(data["R01",DATES[0]],{"open":100,"occupied":95})
            self.assertEqual(a["first_date_columns"],{"open":"D","occupied":"F"})
        finally:wb.close()
    def test_missing_not_zero(self):
        wb,ws=self.fixture()
        try:
            ws.cell(4,4).value=None
            data,_=extract_sheet(ws,{"R01":"Example"},bed_metric,("open","occupied"))
            self.assertIsNone(data["R01",DATES[0]]["open"])
        finally:wb.close()
    def test_duplicate_rejected(self):
        wb,ws=self.fixture()
        try:
            ws.append([c.value for c in ws[4]])
            with self.assertRaisesRegex(ValueError,"duplicate provider"):extract_sheet(ws,{"R01":"Example"},bed_metric,("open","occupied"))
        finally:wb.close()
    def test_bad_header_rejected(self):
        wb,ws=self.fixture()
        try:
            ws.cell(3,4).value="Unknown metric"
            with self.assertRaisesRegex(ValueError,"Unreviewed metric"):extract_sheet(ws,{"R01":"Example"},bed_metric,("open","occupied"))
        finally:wb.close()
    def test_date_and_count(self):
        self.assertEqual(parse_date("Monday\n24-Nov-25"),DATES[0])
        self.assertEqual(cell_count(0),0)
        self.assertIsNone(cell_count("[z]"))
        with self.assertRaises(ValueError):cell_count(1.5)
    def test_no_future_leakage(self):
        rows=[{"date":d,"occupancy":80+i%7} for i,d in enumerate(DATES)]
        result=retrospective(rows)
        self.assertEqual(result["metrics"]["weekday"]["mae"],0)
        self.assertEqual(result["target_n"],77)
        old=result["predictions"][70]["models"]
        rows[71]["occupancy"]=99
        self.assertEqual(retrospective(rows)["predictions"][70]["models"],old)
    def test_gap_and_common_sample(self):
        rows=[{"date":d,"occupancy":90} for d in DATES]
        rows[60]["occupancy"]=None
        result=retrospective(rows)
        self.assertIsNone(result["predictions"][61]["models"]["persistence"]["point"])
        self.assertIsNone(result["predictions"][67]["models"]["weekday"]["point"])
        self.assertLess(result["common_n"],result["target_n"])
