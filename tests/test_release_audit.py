import json
import struct
import tempfile
import unittest
from pathlib import Path
from capacity.atlas import portable_provenance
from capacity.release_audit import image_size,keyed,read_atlas

class ReleaseAuditTests(unittest.TestCase):
    def test_portable_source_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"sources"
            root.mkdir()
            obj={"file":str(root/"nhs_data"/"month.csv"),"nested":[{"source":str(root/"winter.xlsx")}],"label":"Unchanged"}
            self.assertEqual(portable_provenance(obj,root),{"file":"data/nhs_data/month.csv","nested":[{"source":"data/winter.xlsx"}],"label":"Unchanged"})
            unrelated={"file":str(Path(tmp)/"other.xlsx")}
            self.assertEqual(portable_provenance(unrelated,root),unrelated)

    def test_reject_duplicate_and_national_prediction_rows(self):
        row={"provider":"R01","date":"2026-01-12"}
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            keyed([row,row])
        with self.assertRaisesRegex(ValueError,"national"):
            keyed([dict(row,provider="ENG")])
        self.assertEqual(keyed([row]),{("R01","2026-01-12"):row})

    def test_atlas_payload_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"atlas.html"
            expected={"monthly":{},"daily":None}
            path.write_text("<script>const DATA="+json.dumps(expected)+";</script>",encoding="utf-8")
            self.assertEqual(read_atlas(path),expected)
            path.write_text("const DATA={};",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"Unexpected"):
                read_atlas(path)

    def test_png_header_dimensions_and_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"image.png"
            p.write_bytes(b"\x89PNG\r\n\x1a\n"+struct.pack(">I",13)+b"IHDR"+struct.pack(">II",390,844))
            self.assertEqual(image_size(p),(390,844))
            p.write_bytes(b"not a screenshot")
            with self.assertRaisesRegex(ValueError,"Not a PNG"):
                image_size(p)
