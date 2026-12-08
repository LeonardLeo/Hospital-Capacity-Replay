# Data contract

The initial ingestion interface accepts a UTF-8 CSV with exactly these columns:

```text
trust_code,trust_name,observed_on,beds_open,beds_occupied
```

Use ISO calendar dates and nonnegative integer counts or blank cells. Every release contains one observation per trust and date. The adapter for the NHS source layout must first establish the original columns, bed scope and trust granularity. Region and England totals must not be mixed with trust rows. The normalized CSV SHA-256 and source row number are stored. Future adapters must additionally retain original file hashes, sheet and cell references, and mapping decisions.

A publication date must describe the availability of the exact file version, not merely the observation date or nominal weekly schedule. Unknown dates remain null. The latest final monthly files can support retrospective analysis but do not prove the original weekly data values. Same-date disagreements are unresolved; absent values are not converted to zero. Observations with occupied beds above open beds or zero open beds remain available as quality records but are excluded from numeric forecasts.

The example generates one year of synthetic trust-level observations, with a weekly synthetic release schedule. Its Christmas exceptions exercise the documented 2025–26 publication calendar. This calendar is not evidence of the existence of individual historical source files.

The public datasets contain aggregate counts. Patient-level records are not required.
