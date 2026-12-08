import unittest
from capacity.operations import pressure

def row(d,o,c,q="valid"):
    return {"observed_on":d,"beds_open":o,"beds_occupied":c,"quality":q,
            "occupancy":100*c/o if q=="valid" else None}

class PressureTests(unittest.TestCase):
    def test_calendar_denominators_and_gap(self):
        data=[row("2026-01-01",100,96),row("2026-01-02",100,95),
              row("2026-01-04",100,99),row("2026-01-05",100,None,"missing")]
        r=pressure(data,"2026-01-06",days=6)
        self.assertEqual((r["valid_days"],r["high_days"],r["unknown_days"]),(3,3,3))
        self.assertEqual(r["longest_high_run"],2)
        self.assertEqual(r["data_age_days"],1)
        self.assertIsNone(r["free_beds"])
        self.assertEqual(r["window"][2]["quality"],"not available")
    def test_required_capacity(self):
        r=pressure([row("2026-01-01",100,96)],"2026-01-01")
        self.assertEqual(r["free_beds"],4)
        self.assertEqual(r["additional_beds_at_threshold"],2)
    def test_no_data(self):
        r=pressure([],"2026-01-01")
        self.assertEqual(r["unknown_days"],28)
        self.assertIsNone(r["latest_date"])
        self.assertIsNone(r["mean_occupancy"])
    def test_stale_outside_window(self):
        r=pressure([row("2025-11-01",100,90)],"2026-01-01")
        self.assertEqual(r["valid_days"],0)
        self.assertEqual(r["data_age_days"],61)
        self.assertEqual(r["free_beds"],10)
    def test_future_and_duplicates(self):
        r=row("2026-01-02",100,90)
        with self.assertRaises(ValueError):pressure([r],"2026-01-01")
        with self.assertRaises(ValueError):pressure([r,r],"2026-01-02")
    def test_threshold_and_range(self):
        r=pressure([row("2026-01-01",100,94)],"2026-01-01",threshold=90,days=1)
        self.assertEqual(r["high_days"],1)
        with self.assertRaises(ValueError):pressure([],"2026-01-01",threshold=0)
