import csv
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from capacity.normalize import normalize, SCOPE
from capacity.acquire import parse_catalogue

class NormalizeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.csv"
        self.header="Code,Name,Date,Core open,Esc open,Core occupied,Esc occupied\n"
        self.profile={"scope":SCOPE,"mapping_evidence":"Synthetic layout fixture, not an NHS schema",
                      "header_row":1,"sheet":None,"date_format":"%d/%m/%Y",
                      "trust_codes":["R01"],"missing_markers":["","NA"],
                      "columns":{"trust_code":"Code","trust_name":"Name","observed_on":"Date",
                                 "beds_open":["Core open","Esc open"],
                                 "beds_occupied":["Core occupied","Esc occupied"]}}

    def write(self,rows):
        self.path.write_text(self.header+rows,encoding="utf-8")
        self.profile["source_sha256"]=hashlib.sha256(self.path.read_bytes()).hexdigest()

    def test_sum_and_exclude_aggregate(self):
        self.write("R01,Fixture,01/02/2026,100,10,90,8\nENG,England,01/02/2026,1000,100,900,80\n")
        raw,manifest=normalize(self.path,self.profile)
        self.assertEqual(list(csv.reader(io.StringIO(raw.decode())))[1],["R01","Fixture","2026-02-01","110","98"])
        self.assertEqual(manifest["excluded_codes"],{"ENG":1})
        self.assertEqual(manifest["rows"][0]["source_row"],2)
        self.assertEqual(manifest["source_columns"]["Core open"],4)
        self.assertEqual(manifest["normalized_sha256"],hashlib.sha256(raw).hexdigest())

    def test_missing_component_not_zero(self):
        self.write("R01,Fixture,01/02/2026,100,NA,90,0\n")
        raw,_=normalize(self.path,self.profile)
        self.assertEqual(list(csv.reader(io.StringIO(raw.decode())))[1][-2:],["","90"])

    def test_duplicate_trust_date_rejected(self):
        row="R01,Fixture,01/02/2026,100,10,90,8\n"
        self.write(row+row)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            normalize(self.path,self.profile)

    def test_exact_source_hash_required(self):
        self.write("R01,Fixture,01/02/2026,100,10,90,8\n")
        self.path.write_text("changed")
        with self.assertRaisesRegex(ValueError,"exact source bytes"):
            normalize(self.path,self.profile)

    def test_wrong_scope_rejected(self):
        self.write("R01,Fixture,01/02/2026,100,10,90,8\n")
        self.profile["scope"]="critical care"
        with self.assertRaises(ValueError):
            normalize(self.path,self.profile)

    def test_unmapped_header_rejected(self):
        self.write("R01,Fixture,01/02/2026,100,10,90,8\n")
        self.profile["columns"]["beds_open"]=["Unverified","Esc open"]
        with self.assertRaisesRegex(ValueError,"header"):
            normalize(self.path,self.profile)

    def test_invalid_count_rejected(self):
        self.write("R01,Fixture,01/02/2026,-1,10,90,8\n")
        with self.assertRaisesRegex(ValueError,"Unexpected count"):
            normalize(self.path,self.profile)

    def test_no_selected_trust_rejected(self):
        self.write("ENG,England,01/02/2026,100,10,90,8\n")
        with self.assertRaisesRegex(ValueError,"No matched"):
            normalize(self.path,self.profile)

    def test_zero_not_allowed_as_missing(self):
        self.write("R01,Fixture,01/02/2026,100,0,90,0\n")
        self.profile["missing_markers"]=["0"]
        with self.assertRaisesRegex(ValueError,"Numeric counts"):
            normalize(self.path,self.profile)

class CatalogueTests(unittest.TestCase):
    def test_challenge_not_empty_catalogue(self):
        result=parse_catalogue("https://www.england.nhs.uk/a/","<h1>JavaScript is disabled</h1>")
        self.assertEqual(result["status"],"verification challenge")
        self.assertEqual(result["links"],[])

    def test_normal_catalogue(self):
        result=parse_catalogue("https://www.england.nhs.uk/a/",'<a href="data.csv">Data</a>')
        self.assertEqual(result["status"],"discovered")
        self.assertIsNone(result["links"][0]["published_on"])

class WorkbookTests(unittest.TestCase):
    def test_exact_sheet_and_excel_date(self):
        from openpyxl import Workbook
        from datetime import date
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.xlsx"
            book=Workbook()
            ws=book.active
            ws.title="Reviewed sheet"
            ws.append(["Fixture title"])
            ws.append(["Code","Name","Date","Open","Occupied"])
            ws.append(["R01","Fixture",date(2026,2,1),100,91])
            book.save(path)
            book.close()
            profile={"scope":SCOPE,"mapping_evidence":"Synthetic workbook fixture",
                     "source_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                     "header_row":2,"sheet":"Reviewed sheet","date_format":"%Y-%m-%d",
                     "trust_codes":["R01"],"columns":{"trust_code":"Code","trust_name":"Name",
                     "observed_on":"Date","beds_open":["Open"],"beds_occupied":["Occupied"]}}
            raw,manifest=normalize(path,profile)
            self.assertEqual(list(csv.reader(io.StringIO(raw.decode())))[1],["R01","Fixture","2026-02-01","100","91"])
            self.assertEqual(manifest["rows"][0]["source_row"],3)
            profile["sheet"]="Unknown"
            with self.assertRaisesRegex(ValueError,"exact workbook sheet"):
                normalize(path,profile)
