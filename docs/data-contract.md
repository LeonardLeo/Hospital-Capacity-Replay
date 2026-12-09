# Data contract

The initial ingestion interface accepts a UTF-8 CSV with exactly these columns:

```text
trust_code,trust_name,observed_on,beds_open,beds_occupied
```

Use ISO calendar dates and nonnegative integer counts or blank cells. Every release contains one observation per trust and date. The adapter for the NHS source layout must first establish the original columns, bed scope and trust granularity. Region and England totals must not be mixed with trust rows. The normalized CSV SHA-256 and source row number are stored. Future adapters must additionally retain original file hashes, sheet and cell references, and mapping decisions.

A publication date must describe the availability of the exact file version, not merely the observation date or nominal weekly schedule. Unknown dates remain null. The latest final monthly files can support retrospective analysis but do not prove the original weekly data values. Same-date disagreements are unresolved; absent values are not converted to zero. Observations with occupied beds above open beds or zero open beds remain available as quality records but are excluded from numeric forecasts.

The example generates one year of synthetic trust-level observations, with a weekly synthetic release schedule. Its Christmas exceptions exercise the documented 2025–26 publication calendar. This calendar is not evidence of the existence of individual historical source files.

The public datasets contain aggregate counts. Patient-level records are not required.

## Reviewed source mapping

Use `python -m capacity.normalize --source FILE --profile PROFILE.json --output-dir NORMALIZED` to convert a reviewed row-oriented CSV or Excel worksheet. Install `requirements-data.txt` for Excel support and the full test suite. The adapter is layout-configurable, not a claim that a particular NHS file has been verified. The profile must include `source_sha256`, `scope` (adult general and acute beds at 08:00, core plus escalation), `mapping_evidence`, `header_row`, `sheet` (null for CSV), `date_format`, `trust_codes`, and `columns`. The column mapping contains exact header names for `trust_code`, `trust_name`, `observed_on`, and lists of additive headers for `beds_open` and `beds_occupied`. Optional fields are `last_row` and `missing_markers`. Use a reviewed ODS trust allowlist and inspect excluded code counts; the adapter cannot infer the clinical meaning of arbitrary columns. Keep the original file, profile and generated provenance together. The manifest identifies the original and normalized SHA-256, source rows, source column positions and selected worksheet. Counts are never imputed. Missing components invalidate a combined count. A monthly final file without verified version availability remains undated when imported. Do not infer weekly publication dates from a later consolidated file.

The source pages currently present an automated verification challenge. `capacity.acquire --require-links` fails when any catalogue has no links, while retaining a diagnostic report. Manual acquisition through the official catalogue is supported by the mapping adapter; no real workbook layout has yet been validated.
