import csv
import tempfile
import unittest
from pathlib import Path
from capacity.monthly import HEADERS, read_month, month_sequence, number

class MonthlyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"202504-fixture.csv"
    def row(self,code,metric,value,level="Provider",kind="Type 1",period="01/04/2025"):
        return [period,level,"REGION","ICB",code,"Fixture "+code,metric,kind,value]
    def write(self,extra,trail=False):
        rows=[self.row("ENG","Adult G&A beds available","1000","National","All Type"),
              self.row("ENG","Adult G&A beds occupied","900","National","All Type")]+extra
        with self.path.open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.writer(f)
            w.writerow(HEADERS+(["",""] if trail else []))
            for row in rows:w.writerow(row+(["",""] if trail else []))
    def test_monthly_provider_and_aggregate(self):
        self.write([self.row("ENG","Adult G&A beds available","800","National"),
                    self.row("R01","Adult G&A beds available","100"),
                    self.row("R01","Adult G&A beds occupied","95"),
                    self.row("R01","Adult G&A occupancy rate","0.95")],True)
        records,report=read_month(self.path)
        self.assertEqual(len(records),2)
        r=next(r for r in records if r["code"]=="R01")
        self.assertEqual((r["period"],r["occupancy_pct"],r["free_beds"]),("2025-04",95,5))
        self.assertEqual(r["rate_difference_pp"],0)
        self.assertEqual(report["source_rows"],6)
    def test_invalid_not_zero(self):
        self.write([self.row("R01","Adult G&A beds available","0"),
                    self.row("R01","Adult G&A beds occupied","0"),
                    self.row("R02","Adult G&A beds available","[z]")])
        records,_=read_month(self.path)
        self.assertEqual({r["code"]:r["quality"] for r in records if r["level"]=="Provider"},{"R01":"zero open","R02":"missing"})
    def test_duplicate_rejected(self):
        r=self.row("R01","Adult G&A beds available","100")
        self.write([r,r])
        with self.assertRaisesRegex(ValueError,"duplicate"):read_month(self.path)
    def test_period_mismatch_rejected(self):
        self.write([self.row("R01","Adult G&A beds available","100",period="02/04/2025")])
        with self.assertRaisesRegex(ValueError,"monthly period"):read_month(self.path)
    def test_components_not_reconstructed(self):
        self.write([self.row("R01","Adult G&A beds available","100"),
                    self.row("R01","Adult G&A beds occupied","90"),
                    self.row("R01","Adult core beds available","80"),
                    self.row("R01","Adult escalation beds available","10")])
        r=next(r for r in read_month(self.path)[0] if r["code"]=="R01")
        self.assertEqual(r["component_difference"],10)
        self.assertEqual(r["open"],100)
    def test_scope_and_periods(self):
        self.assertEqual(len(month_sequence()),24)
        self.assertEqual(month_sequence()[0],"2024-04")
        self.assertEqual(month_sequence()[-1],"2026-03")
        self.assertIsNone(number("[z]"))
        with self.assertRaises(ValueError):number("unknown")
