# Additional June–December 2025 evaluation

This package contains a newly acquired additional-period evaluation at the same five stations. The candidate set, selection rules, 2024 calibration, gap schedule, dates, and analysis code were frozen in this execution before acquisition. A source-QA amendment was fixed after acquisition and before scoring because Potomac changed its observation cadence. Both the amended grid-aligned evaluation and the strict original-cadence sensitivity are included.

This is not an externally registered study, and the archive cannot establish that these dates had never been inspected by any researcher. The local-trend candidate was motivated by earlier May 2025 findings. The additional period does not retroactively make that May comparison confirmatory.

## Reproduce the saved results offline

Run from the repository root after installing its Python dependencies. These commands use the included raw responses and frozen design; they do not contact NOAA or USGS.

```bash
python analysis/run_additional_period_cadence.py evaluate --mode aligned --repo . --output reproduced/additional_period_aligned
python analysis/run_additional_period_cadence.py evaluate --mode strict --repo . --output reproduced/additional_period_strict
python analysis/verify_additional_period.py --repo . --results reproduced
```

The data directory defaults to `additional_data/june_december_2025`. Use `--data-dir` to point to a different copy. The result directory contains `case_scores.csv`, exclusions, source-linked observations, physical-unit errors, method/gate summaries, month/station/duration strata, bootstrap replicates and bounds, hidden-target invariance checks, and a run summary.

Do not rerun `freeze` or `acquire` against the preserved data directory. Those commands deliberately refuse to overwrite a completed freeze or acquisition. The original preparation sequence was:

```bash
python analysis/run_additional_period.py freeze --repo .
python analysis/run_additional_period.py acquire --repo .
python analysis/run_additional_period_cadence.py amend --repo .
```

The third command uses source timestamps and quality metadata only. It was needed after observing the cadence change. The original engine is retained unchanged. The amended engine verifies the original freeze and its own amendment manifest before running. Editing either frozen engine will stop replay, which prevents an undocumented implementation change.

## Design and chronology

| Event | Local execution record in UTC |
| --- | --- |
| Original design frozen | 2026-12-03 12:36:11.896762 |
| Acquisition started | 2026-12-03 12:36:20.685847 |
| All 35 monthly requests completed | 2026-12-03 12:37:21.582725 |
| Cadence amendment frozen before scoring | 2026-12-03 12:39:40.593669 |
| Strict evaluation completed | 2026-12-03 12:40:16.189543 |
| Aligned evaluation completed | 2026-12-03 12:40:17.416832 |

The first evaluation attempt was interrupted during input ingestion after the cadence issue was recognized. It produced no case-score files or reconstruction summaries, and no outcomes were inspected before the amendment was fixed. These are internal execution records, not independent external timestamps.

The original freeze manifest SHA-256 is `ec71230f4de69a0fafd27ea2f5ad5b8b34bd7795fe9a05834aa00f19e109b46e`. The source-QA amendment manifest SHA-256 is `f2a76c720f0cdafa933fc2ade89c99069bb7641cf1ef7adfd54a72809a85d6e9`. The acquisition manifest SHA-256 is `2063ad0051580e8397ab54647e916774942c46bcb16103508aafb9c06f67340e`.

The original design and selected methods are in `design/`. The source-QA amendment and cadence audit are in `cadence_amendment/`. The acquisition manifest records each URL, response hash, request/retrieval time, byte size, and item count. `SOURCE_SHA256.csv` provides the source-file integrity table.

## Methods and eligibility

The evaluation covers 214 days, June 1–December 31, 2025. Five series and four gaps per day give 4,280 planned windows. Durations and UTC start times are 30 min at 02:00, 60 min at 07:00, 180 min at 12:00, and 360 min at 17:00. Each artificial gap is masked separately. Its complete target and four visible observations on each side must exist on the expected grid within the same contiguous series.

The expanded selector chooses among linear interpolation, PCHIP, harmonic least squares, and the fixed local-trend smoother. It uses only the original Phase 18 training rows and original seeded training masks: 234 unique training windows across the 20 station-duration cells. The fixed local-trend smoother uses a second-difference penalty of 20 and at most 48 observed samples on each side. Masked values receive zero fitting weight and are explicitly erased before solving. No additional-period readings select a method or tune a hyperparameter.

PCHIP uses four observations on each side. The harmonic method uses up to 24 h of context on each side, stopping at natural discontinuities or the analysis boundary; it falls back to linear interpolation if fewer than 20 visible context samples exist. The same minimum four-per-side eligibility check applies to all methods before scoring. The local-trend smoother is bounded by the training split during selection and by the calibration-period boundaries during calibration.

The expanded choices are eight local-trend, five PCHIP, four linear, and three harmonic cells. Removing local trend reproduces all 20 original frozen method choices. Persistence is retained as a comparator, not a selection candidate. Seven policies are scored on identical eligible masks: the five individual methods, the original frozen selector, and the expanded selector.

Every policy is calibrated on the original September 8–14, 2024 masks, using the original seed and cap of 18 windows per station-duration cell. Its conservative multiplier is the maximum of the station multiplier and the multiplier pooled across the five MAIN series, at the rank `ceil((n+1)*0.90)` of scaled maximum gap error. For the original selector, the exact archived conservative multiplier is used after numerical reconciliation. The scale and training IQRs remain unchanged. The inherited normalized halfwidth allowance is 0.30; it is not retuned for the expanded selector and carries no selected-risk guarantee.

NOAA observations require `q=v`, flags `0,0,0,0`, and a finite value. USGS observations require `Approved`, the fixed time-series ID, parameter `00065`, feet, and a finite value. Metadata and source identifiers are preserved. The reported unit/datum labels remain station-specific: NOAA metres relative to local MSL and USGS feet relative to local gage zero. They are not a common vertical reference.

## Why two cadence modes are included

Potomac uses the same approved time-series ID throughout, but changes from 15-min to 5-min readings. The first observed 5-min transition ends at **2025-06-26 13:20 UTC**, following the reading at 13:15 UTC. The raw timestamp audit records 54,097 five-minute transitions and 2,002 fifteen-minute transitions, with additional longer discontinuities.

The **strict** run keeps all approved source rows and records a cadence exclusion whenever the required target/context sequence is not contiguous at the original cadence. It yields 3,447 eligible windows and 833 exclusions. Of these exclusions, 751 arise from the Potomac cadence change; Potomac contributes only 47 eligible windows. Monthly strata after June consequently contain four supported stations. The `n_stations_with_cases` field makes that denominator explicit.

The **aligned** run selects actual, approved USGS observations at 00, 15, 30, and 45 min past each hour, with zero seconds and microseconds. It leaves NOAA on its original 6-min grid. It never averages or interpolates values and never combines time-series IDs. It omits 36,066 off-grid Potomac readings, with each omitted record retained in the audit output. This was a source-QA amendment made before scoring, not part of the original preacquisition specification.

All 35 monthly requests succeeded. They returned 230,915 records; 250 NOAA records failed the frozen QA rule. Alignment retained 194,599 actual observations and produced **4,198 eligible windows**, with 82 exclusions. Every month in the aligned analysis has cases from all five stations.

## Numerical results

The primary aggregate first averages NMAE across eligible gaps within each station and then averages the five station means. The equal-gap aggregate is reported separately because eligible counts differ.

| Policy | Aligned equal-station NMAE | Strict equal-station NMAE |
| --- | ---: | ---: |
| Persistence | 0.213885 | 0.221615 |
| Linear | 0.084934 | 0.085902 |
| PCHIP | 0.069985 | 0.072145 |
| Harmonic | 0.256090 | 0.274869 |
| Fixed local trend | 0.045389 | 0.046466 |
| Original selector | 0.049758 | 0.050725 |
| Expanded selector | 0.043216 | 0.044510 |

In the aligned analysis the expanded selector has 38.25% lower mean NMAE than PCHIP, 13.15% lower than the original selector, and 4.79% lower than the fixed local-trend smoother. These comparisons are for this period and these stations; they do not establish universal superiority. The full monthly results show, for example, that fixed local trend has lower mean NMAE than the expanded selector in December. Reporting only the aggregate would hide this variation.

The expanded selector's intervals cover 4,124/4,198 complete gaps (98.24%). The inherited gate accepts 2,281/4,198 gaps (54.34%). Among accepted gaps, 2,211/2,281 are covered (96.93%); 56 exceed the illustrative primary tolerance and 11 exceed the secondary tolerance. Equal-station all-gap coverage and acceptance are 98.26% and 54.91%, respectively. These differ from pooled count fractions.

Conditional coverage still varies sharply. Choptank's intervals cover only **127/171 accepted gaps (74.27%)**, despite covering 811/855 overall (94.85%). A small physical-unit error can coexist with poor interval coverage at this station. The new period therefore strengthens the estimator comparison but does not remove the selective-coverage limitation.

### Descriptive block uncertainty

The preacquisition plan uses 2,000 paired resamples with seed `20261203`. Its 43 nonoverlapping five-day blocks are anchored at June 1; the final block has four days. Blocks are resampled independently within each fixed station, keeping all methods and durations paired within a sampled block, and station means are averaged equally. This describes sensitivity to these temporal blocks; it is not a representative station-population confidence interval or an external replication.

For the aligned analysis, the 2.5th–97.5th percentile intervals for mean NMAE differences are:

| Paired difference | Estimate | Descriptive interval |
| --- | ---: | ---: |
| Expanded minus PCHIP | −0.026769 | [−0.029785, −0.023745] |
| Expanded minus original selector | −0.006542 | [−0.007517, −0.005612] |
| Expanded minus fixed local trend | −0.002173 | [−0.003597, −0.000643] |

All 2,000 aligned replicates are defined. In the strict sensitivity, five draws leave Potomac without any eligible sampled cases. These draws are retained as undefined rather than silently redrawn; bounds use the 1,995 defined replicates, and the valid/undefined counts are reported. The shorter last block and the strict run's highly uneven temporal support should remain visible when interpreting the intervals.

## Verification and output map

The independent verifier passed **140 checks**. It checked every retained observation against its indexed raw source, proved that alignment selects an unchanged subset of actual values, checked all source hashes and all gate arithmetic, independently reconstructed persistence/linear scores from observation timestamps, and reconciled station weighting. The aligned and strict executions also passed 165 and 140 hidden-target-erasure checks. The other four stations' case scores and decisions are identical across cadence modes.

Use round-trip floating-point parsing when comparing CSV score files in Python:

```python
scores = pandas.read_csv(path, float_precision="round_trip", dtype={"station": str})
```

This preserves floating-point values close to a strict `>` stress-tolerance boundary. Matching cases use `(case_id, policy)`. Score fields include `mae`, `rmse`, `max_abs_error`, `nmae`, `nrmse`, `visible_scale`, `q_conservative`, `halfwidth`, and `normalized_halfwidth`; decision fields are `covered`, `accepted`, `over_primary`, and `over_secondary`. The tolerance comparisons preserve the original strict-comparison implementation.

| Location | Contents |
| --- | --- |
| `design/` | Original frozen configuration, protocol, selected methods, all training/calibration cases, quantiles, and integrity manifest |
| `cadence_amendment/` | Source cadence counts/first transitions, amendment protocol/configuration, and amendment integrity manifest |
| `raw/NOAA/`, `raw/USGS/` | Exact public provider responses |
| `acquisition_manifest.json`, `SOURCE_SHA256.csv` | URLs, dates, counts, hashes, and acquisition completeness |
| `results/additional_period_aligned/` | Primary amended additional-period results |
| `results/additional_period_strict/` | Strict original-cadence sensitivity |
| `method_gate_summary_all_strata.csv` in each result directory | Overall, station, duration, month, station-duration, and station-month results, including actual station counts |
| `case_scores.csv` in each result directory | Every policy on every eligible case, with source-linked boundaries |
| `excluded_windows.csv` in each result directory | Every scheduled but ineligible case and its reason |
| `physical_unit_errors.csv` in each result directory | MAE, per-gap RMSE, and maximum errors by station and duration |
| `bootstrap_summary.csv`, `bootstrap_replicates.csv` | All descriptive bounds and resamples |
| `results/additional_period_verification_checks.csv` | The 140 independent verification checks |

Observation audit CSVs use gzip compression; all other CSVs can be opened directly. The largest individual file is approximately 16.6 MB; every included file is below 100 MB. Source data remain governed by their providers' terms; the repository's software license does not replace source-data terms.

Official API references: [NOAA CO-OPS Data Retrieval API](https://api.tidesandcurrents.noaa.gov/api/prod/) and [USGS OGC API documentation](https://api.waterdata.usgs.gov/docs/ogcapi/).

The experiment still covers only five stations and seven additional months. It does not provide a 12-month multi-station expansion, flow-regime or storm-surge stratification, independently adjudicated physical sensor-fault truth, or true reconstruction error during naturally missing observations.
