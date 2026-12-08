import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from capacity.additional_sources import IUC_LAYOUT, iuc_columns, snapshot
from capacity.winter import DATES

def headers(sheet):
    stride,fields=IUC_LAYOUT[sheet]
    rows=[[None]*461 for _ in range(14)]
    rows[12][1:4]=["Region","Code","NHS 111 area name"]
    for _,(offset,label) in fields.items():
        for w in range(18):
            c=5+w*stride+offset
            rows[12][c]=label
            rows[13][c:c+7]=[date.fromisoformat(v) for v in DATES[w*7:w*7+7]]
    return rows

class AdditionalSourcesTests(unittest.TestCase):
    def test_all_three_layouts(self):
        for sheet,(stride,fields) in IUC_LAYOUT.items():
            columns=iuc_columns(headers(sheet),stride,fields)
            self.assertEqual(set(columns),set(fields))
            for metric,cols in columns.items():
                self.assertEqual(len(cols),126)
                self.assertEqual(len(set(cols)),126)
                self.assertEqual(cols[0],6+fields[metric][0])
                self.assertEqual(cols[7]-cols[0],stride)

    def test_shifted_date_rejected(self):
        sheet="Calls Received"
        rows=headers(sheet)
        rows[13][5]=date(2025,11,25)
        with self.assertRaisesRegex(ValueError,"date mismatch"):
            iuc_columns(rows,*IUC_LAYOUT[sheet])

    def test_wrong_metric_rejected(self):
        sheet="Calls Answered in 60s"
        rows=headers(sheet)
        rows[12][13]="B02: Number of calls abandoned"
        with self.assertRaisesRegex(ValueError,"heading mismatch"):
            iuc_columns(rows,*IUC_LAYOUT[sheet])

    def test_service_area_identity_required(self):
        sheet="Calls Received"
        rows=headers(sheet)
        rows[12][3]="Hospital name"
        with self.assertRaisesRegex(ValueError,"identity headings"):
            iuc_columns(rows,*IUC_LAYOUT[sheet])

    def test_snapshot_requires_unique_approved_file(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"source.xlsx"
            p.write_bytes(b"reviewed")
            digest=sha256(p.read_bytes()).hexdigest()
            self.assertEqual(snapshot(root,"*.xlsx",digest),p)
            with self.assertRaisesRegex(ValueError,"changed"):
                snapshot(root,"*.xlsx","bad")
            (root/"duplicate.xlsx").write_bytes(b"reviewed")
            with self.assertRaisesRegex(ValueError,"Expected one"):
                snapshot(root,"*.xlsx",digest)
