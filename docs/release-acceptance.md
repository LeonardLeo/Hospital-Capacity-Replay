# Release acceptance record

This record separates confirmed evidence from release gates. The acceptance threshold is at least 18/20 across five four-point dimensions: analytical correctness, engineering quality, practical usefulness, visual design and user experience, and documentation and reproducibility. Passing tests alone does not constitute acceptance.

## Round 1: analytical reconciliation

Run [151](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48172878976) passed 102 unit tests, independent source and numerical checks, and the full real-data browser suite. BuildML 2.7.1 independently reproduced 20,066 scored point forecasts across 66 fits. A separate recomputation of the exported forecasts agreed with the 10,033 matched point observations and 8,199 calibrated observations, MAE, Brier scores and both interval coverage measures. The provider-disjoint fit manifests exclude each target provider group from earlier training targets. All 127,512 supplementary values were verified; the 252 conflicting staffing calendar positions remain explicitly quarantined.

Known research limitations: one consolidated winter, no verified historical release vintages, and no prospective clinical evaluation. No unusual observations are removed to improve accuracy.

## Round 2: application and visual quality

The 21 full-page screenshots from run 151 were inspected across all seven views. The review identified inconsistent source-register numbering, tablet date-control compression and small mobile chart labels. The responsive layout, accessible plotted-data tables, skip navigation and keyboard-scrollable custom chart regions address these defects. The first stricter browser run [175](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48183115384) passed the three-size functional suite but correctly failed on the date field's label association. The date input now has an explicit label. An independent Chromium check on the run-175 generated HTML with that exact markup correction passed seven views at 320, 390, 768 and 1440px, keyboard navigation, accessible plotted-data tables, offline operation, and replay state preservation on resize. The subsequent initial-view correction uses a valid observed date and explicitly tests the zero-open-bed day. Both the push and PR workflows for source commit e2cee1821bec4c7c887e53feb6e3a42eb18e51c3 passed. The 21 new full-page screenshots were retrieved and visually checked across desktop, tablet and mobile.

## Round 3: repository and reproducibility

Source paths are portable in generated artefacts. The release audit compares full and monthly-only embedded data with their exported reports, checks forecast identities, cutoffs and provider membership, verifies screenshot dimensions and produces file hashes. An independent check of the run-175 artefacts confirmed the monthly payload and source/forecast exports agree and all 35 PNG files decode. The README and methodology now describe the actual BuildML proof and verified additional sources, retain the limitations, and include explicit NHS attribution.

The screenshot publisher is opt-in on an explicit release commit to the development branch. It can publish the 14 viewport previews and their hashes only after all four validation jobs pass. It never writes from a PR or unrelated branch, and it refuses to update a moved branch. Run [184](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48184058338) passed the complete validation and screenshot publishing jobs. Run [185](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48184070289) independently passed the four PR validation jobs. The release manifest checksummed 50 files; all 50 hashes were independently reproduced. The screenshot-only commit 9fddc62b3fe914b7c9f0c6191e6bc6330a37c2fb contains 14 PNGs, a gallery, a checksum manifest and README embeds. Each of the 14 Git blob identifiers was matched against the independently downloaded validated artefact. All internal README methodology links were verified. No application code changed in the screenshot publication commit.

## Acceptance gate

All three technical acceptance rounds are complete for the validated source revision and its documentation-only screenshot publication. The branch remains draft for final human acceptance before merge. No claim of formal accessibility conformance or clinical deployment readiness is made. A software licence for the author's own code has not been selected; the data attribution is separate. The project is an independent portfolio research application.

## Technical acceptance assessment

| Dimension | Score / 4 | Evidence and deduction |
| --- | ---: | --- |
| Analytical correctness | 3.75 | Independent source reconciliation, matched chronological forecasts, calibration and provider-disjoint evaluation. Limited to the consolidated winter. |
| Engineering quality | 3.75 | 106 passing unit tests, all four validation jobs, offline browser, explicit BuildML parity and checksum gate. Single-file payload is relatively large and only Chromium was tested. |
| Practical usefulness | 3.50 | Seven usable research views, source traces, downloadable data and replay. Not a live or clinically validated operational tool. |
| Visual design and user experience | 3.75 | Distinct editorial design, 21 inspected full-page captures, responsive controls, keyboard navigation and chart-data disclosures. Dense research tables still need horizontal scrolling on small screens; no formal screen-reader audit. |
| Documentation and reproducibility | 3.75 | Current README screenshots, 14 verified committed images, source attribution, detailed methods and release manifest. Author's software licence remains unspecified. |
| Total | 18.50 / 20 | Technical threshold met; final human acceptance remains outstanding. |

The screenshot-publishing commit changes only presentation files; this record is a further documentation-only update. The validated source revision and the screenshot manifest identify the exact application used for the assessment.
