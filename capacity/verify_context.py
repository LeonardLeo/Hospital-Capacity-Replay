"""Independent, fixed-coordinate validation of supplementary NHS workbook counts.

Read the OOXML directly, without the production workbook classifier or parser.
The approved layouts and hashes are specific to the supplied source snapshots.
"""
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import PurePosixPath
import posixpath
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
START = date(2025, 11, 24)
DATES = [(START + timedelta(days=i)).isoformat() for i in range(126)]
LAYOUT = {
    "discharge": {"sheet": "Table 2", "header": 3, "first": 5, "stride": 3,
        "fields": {"not_meeting_criteria": (0, "number of patients who no longer meet the criteria to reside"),
                   "discharged": (1, "number of patients discharged"),
                   "remaining": (2, "number of patients remaining in hospital who no longer meet the criteria to reside")},
        "providers": 118, "sha256": "f95ee32bcf013a25399356a8860ca88108774e9fece6a53f9686bac7f3192b60"},
    "ambulance": {"sheet": "Handovers", "header": 5, "first": 4, "stride": 14,
        "fields": {"known": (0, "handover time known"), "over60": (4, "over 60 minutes"),
                   "all": (6, "all handovers")},
        "providers": 127, "sha256": "c0cce90c66c2b36c44adfca59bdcba884b72ba47529cc207a5e416f6309c3329"},
}


def col(index):
    result = ""
    while index:
        index, rem = divmod(index - 1, 26)
        result = chr(65 + rem) + result
    return result


def sheet_cells(path, name):
    with ZipFile(path) as z:
        book = ET.fromstring(z.read("xl/workbook.xml"))
        relations = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets = {r.attrib["Id"]: r.attrib["Target"] for r in relations}
        sheets = [s for s in book.findall("s:sheets/s:sheet", NS) if s.attrib["name"] == name]
        if len(sheets) != 1:
            raise ValueError(f"Missing or ambiguous worksheet: {name}")
        rid = sheets[0].attrib["{" + NS["r"] + "}id"]
        target = targets[rid]
        target = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = ["".join(t.text or "" for t in si.findall(".//s:t", NS))
                       for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("s:si", NS)]
        root = ET.fromstring(z.read(target))
        cells = {}
        for c in root.findall(".//s:sheetData/s:row/s:c", NS):
            kind = c.get("t", "n")
            v = c.find("s:v", NS)
            if kind == "inlineStr":
                value = "".join(t.text or "" for t in c.findall(".//s:t", NS))
            elif v is None or v.text is None:
                value = None
            elif kind == "s":
                value = strings[int(v.text)]
            elif kind in ("n", "str", "d"):
                value = v.text
            else:
                value = ("unsupported", kind, v.text)
            cells[c.attrib["r"]] = value
        return cells


def count(value):
    if value is None or isinstance(value, str) and value.strip().lower() in (
        "", "-", "–", "..", "n/a", "na", "[z]", "[x]", "[c]", "[u]", "*", "[s]"):
        return None
    n = Decimal(str(value).strip())
    if not n.is_finite() or n < 0 or n != n.to_integral_value():
        raise ValueError(f"Invalid count: {value!r}")
    return int(n)


def header_date(value):
    value = str(value).strip()
    try:
        n = Decimal(value)
        if n == n.to_integral_value() and 40000 < n < 60000:
            return (date(1899, 12, 30) + timedelta(days=int(n))).isoformat()
    except Exception:
        pass
    for part in (value, value.split()[-1] if value else ""):
        for fmt in ("%Y-%m-%d", "%d-%b-%y", "%d-%b-%Y", "%d/%m/%Y", "%d/%m/%y", "%d %B %Y", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(part, fmt).date().isoformat()
            except ValueError:
                continue
    raise ValueError(f"Unexpected calendar heading: {value!r}")


def verify_context(daily):
    report = {}
    trusts = {t["code"]: t for t in daily["trusts"]}
    for name, spec in LAYOUT.items():
        audit = daily["audit"][name]
        from pathlib import Path
        path = Path(audit["file"])
        digest = sha256(path.read_bytes()).hexdigest()
        if digest != spec["sha256"]:
            raise ValueError(f"{name}: source snapshot changed")
        cells = sheet_cells(path, spec["sheet"])
        first, stride, header = spec["first"], spec["stride"], spec["header"]
        for i, day in enumerate(DATES):
            base = first + i * stride
            date_row = 2 if name == "discharge" else 3
            if header_date(cells.get(f"{col(base)}{date_row}")) != day:
                raise ValueError(f"{name}: shifted calendar at {day}")
            for offset, label in spec["fields"].values():
                actual = " ".join(str(cells.get(f"{col(base+offset)}{header}") or "").lower().split())
                if actual != label:
                    raise ValueError(f"{name}: shifted metric {actual!r} at {day}")
        # Use fixed identity-column positions, not parser audit row references.
        provider_rows = {}
        row_numbers = sorted({int("".join(c for c in addr if c.isdigit())) for addr in cells})
        for row in row_numbers:
            if row <= header:
                continue
            identity = {str(cells.get(f"{col(i)}{row}") or "").strip() for i in range(1, first)}
            matched = identity & set(trusts)
            if len(matched) > 1:
                raise ValueError(f"{name}: ambiguous identity at row {row}")
            if matched:
                code = matched.pop()
                if code in provider_rows:
                    raise ValueError(f"{name}: duplicate {code}")
                provider_rows[code] = row
        # The primary mapping may include a monthly-only provider. Record that
        # separately rather than silently forcing the intersection to its count.
        totals = Counter()
        examples = []
        for code, trust in trusts.items():
            source_row = provider_rows.get(code)
            for rec in trust["records"]:
                observed = rec.get(name)
                if source_row is None:
                    if observed is not None:
                        raise ValueError(f"{name}: unexpected record for {code}")
                    totals["unmatched_provider_days"] += 1
                    continue
                base = first + DATES.index(rec["date"]) * stride
                expected = {field: count(cells.get(f"{col(base+offset)}{source_row}"))
                            for field, (offset, _) in spec["fields"].items()}
                if expected != observed:
                    raise ValueError(f"{name}: {code} {rec['date']} expected {expected}, observed {observed}")
                totals["verified_provider_days"] += 1
                totals["verified_cells"] += len(expected)
                totals["complete_days"] += all(v is not None for v in expected.values())
                for field, value in expected.items():
                    totals[field + "_missing"] += value is None
                if name == "ambulance":
                    known, over, all_ = (expected[k] for k in ("known", "over60", "all"))
                    totals["invalid_relationship_days"] += (known is not None and over is not None and over > known) or (known is not None and all_ is not None and known > all_)
                if len(examples) < 3 and all(v is not None for v in expected.values()):
                    examples.append({"provider": code, "date": rec["date"], "row": source_row, "values": expected})
        if audit["matched_providers"] != spec["providers"]:
            raise ValueError(f"{name}: mapping provider count changed")
        report[name] = {"sha256": digest, "sheet": spec["sheet"], "source_matched_providers": spec["providers"],
                        "bed_cohort_matched_providers": len(provider_rows), "counts": dict(totals), "examples": examples}
    return report
