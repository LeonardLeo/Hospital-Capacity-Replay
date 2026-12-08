# Release acceptance record

This record separates confirmed evidence from release gates. The acceptance threshold is at least 18/20 across five four-point dimensions: analytical correctness, engineering quality, practical usefulness, visual design and user experience, and documentation and reproducibility. Passing tests alone does not constitute acceptance.

## Round 1: analytical reconciliation

Run [151](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48172878976) passed 102 unit tests, independent source and numerical checks, and the full real-data browser suite. BuildML 2.7.1 independently reproduced 20,066 scored point forecasts across 66 fits. A separate recomputation of the exported forecasts agreed with the 10,033 matched point observations and 8,199 calibrated observations, MAE, Brier scores and both interval coverage measures. The provider-disjoint fit manifests exclude each target provider group from earlier training targets. All 127,512 supplementary values were verified; the 252 conflicting staffing calendar positions remain explicitly quarantined.

Known research limitations: one consolidated winter, no verified historical release vintages, and no prospective clinical evaluation. No unusual observations are removed to improve accuracy.

## Round 2: application and visual quality

The 21 full-page screenshots from run 151 were inspected across all seven views. The review identified inconsistent source-register numbering, tablet date-control compression and small mobile chart labels. The responsive layout, accessible plotted-data tables, skip navigation and keyboard-scrollable custom chart regions address these defects. The first stricter browser run [175](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48183115384) passed the three-size functional suite but correctly failed on the date field's label association. The date input now has an explicit label. An independent Chromium check on the run-175 generated HTML with that exact markup correction passed seven views at 320, 390, 768 and 1440px, keyboard navigation, accessible plotted-data tables, offline operation, and replay state preservation on resize. The latest exact revision still requires the full hosted workflow and visual inspection.

## Round 3: repository and reproducibility

Source paths are portable in generated artefacts. The release audit compares full and monthly-only embedded data with their exported reports, checks forecast identities, cutoffs and provider membership, verifies screenshot dimensions and produces file hashes. An independent check of the run-175 artefacts confirmed the monthly payload and source/forecast exports agree and all 35 PNG files decode. The README and methodology now describe the actual BuildML proof and verified additional sources, retain the limitations, and include explicit NHS attribution.

The screenshot publisher is opt-in on an explicit release commit to the development branch. It can publish the 14 viewport previews and their hashes only after all four validation jobs pass. It never writes from a PR or unrelated branch, and it refuses to update a moved branch. A final repository review must verify those committed files, their manifest, the README links and the exact revision's validated results.

## Acceptance gate

The development branch remains draft until the final workflow, new browser screenshot inspection, and all three reviews are complete. No claim of formal accessibility conformance or clinical deployment readiness is made. A software licence for the author's own code has not been selected; the data attribution is separate. The project is an independent portfolio research application.
