# Additional winter source review

## Confirmed COVID-19 patients

The `Covid Total Patients` worksheet in `Web-File-Timeseries-Covid-Acute-gf796d.xlsx` defines total beds occupied by confirmed COVID-19 patients at 08:00. Its provider identity fields are columns B–D. Calendar rows 14 and 15 both match the 126-day period 24 November 2025 to 29 March 2026. The workbook was published on 2 April 2026 and labelled provisional.

All 134 providers in the bed cohort match the COVID patient series. England is a separate published total. Seven regional aggregate rows are not used in the provider comparison. The direct XML verification covers 17,010 counts (135 series x 126 dates); none are missing. The national series starts at 807, peaks at 876 on 1 December 2025 and ends at 372 on 29 March 2026. These are daily snapshots, not distinct patient admissions or cumulative people. No ratio to adult G&A bed occupancy is computed because the denominator populations need not match.

The companion `Total Absences` and `Covid Absences` sheets are quarantined. Row 14 labels E as 25 November 2025 and DZ as 30 March 2026; row 15 labels E as 24 November 2025 and DZ as 29 March 2026. All 126 headings conflict in each sheet. The audit retains the original date pairs and columns. Neither calendar is assumed correct without authoritative clarification. These staff counts are not dated, aggregated or used as predictors.

## NHS 111 integrated urgent care

The `Calls Received`, `Calls Answered in 60s` and `Calls Abandoned` sheets in `Web-File-Timeseries-NHS111-xk360n.xlsx` use seven-day blocks with separator columns. The original metric labels and exact dates are checked for every block. There are 28 NHS 111 service areas and a separate published England aggregate. The seven regional aggregate rows in each sheet are preserved in the excluded-row audit; they are not mixed with service areas. Area codes and identities must agree across the three sheets.

The selected count definitions are A01 (received), A03 (answered), B01 (answered within 60 seconds) and B02 (abandoned). The repeated A03 values in the two response workbooks must agree for every area and date. XML-based verification compares 18,270 cells, including the repeated A03 counts. All 3,654 area-day records are complete and B01 never exceeds A03. The selected metrics are descriptive; the workbook's other sheets are not imported into this view.

Weekly response rates are ratios of summed counts, not averages of daily percentages:
- Within 60 seconds = B01 / A03.
- Abandonment = B02 / (B02 + A03).

Missing counts invalidate the relevant weekly total or rate; zero denominators yield no rate. The published national summary for the week ending 29 March reconciles to 391,672 received, 360,276 answered, 270,701 answered within 60 seconds and 17,597 abandoned. Across the complete 18-week period, published England daily counts sum to 7,187,410 received, 6,664,893 answered, 5,200,508 within 60 seconds and 288,964 abandoned. Counts are contacts, not distinct people. No claim is made that received equals answered plus abandoned.

NHS 111 areas have different geographic identities from hospital providers. The atlas keeps the two populations separate and does not infer a catchment or causal relationship. No additional COVID or NHS 111 value enters any of the existing forecast models.

## Verification and output

The `additional-source-audit.json` export contains original worksheet names, file hashes, date columns, provider and area identities, source rows, excluded aggregates, and quarantined staffing headers. The approved snapshots are pinned by SHA-256. The build rejects a changed file or calendar, changed metric labels, missing required identities, count relationship failures and changed golden source totals. The new 35,280 cell checks complement the 92,232 existing discharge and ambulance checks.

Workflow run 127 independently checked the approved source values before the new browser view was added. Later runs exercise the complete interface and regression gates. The new Winter context view presents daily COVID counts and NHS 111 contact volumes and response rates with separate selectors.
