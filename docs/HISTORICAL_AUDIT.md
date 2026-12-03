# Historical development and Potomac event audit

## Reproduction status

`analysis/run_historical_audit.py` replays the unchanged archived Phase 18 and Phase 19 implementations using recovered original inputs. The verified run checked 8,811 canonical Phase 18 observations against nine raw observation files and reproduced all 36 historical series-duration method choices, including all 20 choices in the five-series main study. The four Phase 18 legacy quantiles matched exactly. Phase 19 verification checked 33 archived files containing 33,584 observations; its interval multipliers matched the frozen CSVs to at most 2.42 × 10⁻¹¹, consistent with their saved decimal precision. The MAIN tuning threshold remained 0.30, while the supplementary EA rule selected no eligible threshold.

These results restore the missing training-data reproduction path. They do not establish independent physical validation, external preregistration, or previously unseen evaluation data.

## Exact training and normalization periods

The original program split each series by observed row count: the first half was used for method selection and the fixed IQR, the next quarter for legacy Phase 18 calibration, and the final quarter for its legacy test. Naturally absent records were not filled to form those partitions. IQR used NumPy's linear percentile interpolation.

| Main series | Training records | First training timestamp, UTC | Last training timestamp, UTC | Frozen IQR |
| --- | ---: | --- | --- | ---: |
| NOAA 8518750 | 840 | 2024-09-01 00:00 | 2024-09-04 11:54 | 0.95825 m |
| NOAA 8724580 | 840 | 2024-09-01 00:00 | 2024-09-04 11:54 | 0.24025 m |
| NOAA 9414290 | 840 | 2024-09-01 00:00 | 2024-09-04 11:54 | 0.84200 m |
| USGS 01491000, Choptank | 336 | 2024-09-01 00:00 | 2024-09-04 11:45 | 0.04000 ft |
| USGS 01646500, Potomac | 782 | 2024-08-16 00:00 | 2024-08-29 20:00 | 0.48000 ft |

Thus the Choptank normalizer is a short, low-variability training-period statistic, not an annual IQR. Potomac's archived development series comprises three continuous runs: 16 August 00:00–21 August 02:30, 26 August 19:30–30 August 23:45, and 1 September 00:00–7 September 23:45 UTC. Its first 782 observed rows end before September. Eligible masks and their context cannot bridge these discontinuities.

The exact boundaries of all nine series and all three original splits are in `results/historical_audit/phase18_exact_periods.csv`. Training masks, error scores and selected methods are supplied at case level in the same directory. Selection used up to 12 windows per series-duration cell, subject to eligibility and nonoverlap within that cell; some six-hour cells contain 10 or 11 windows.

The recovered IQRs also match every normalizer saved in the May 2025 evaluation. The mean adaptive original-unit MAEs are approximately 0.035819 m at Battery, 0.015613 m at Key West, 0.024535 m at San Francisco, 0.006177 ft at Choptank, and 0.007996 ft at Potomac. Exact checks are in `may_original_unit_error_verification.csv`.

The USGS raw value strings in these archives occur in 0.01 ft reporting increments. This observation does not establish instrument resolution, calibration accuracy, or the uncertainty of an individual reading. See `phase18_reporting_increment.csv` and `phase19_and_may_reporting_increment.csv` for file-level checks, including May.

## Distinct calibration and tuning periods

Phase 19 main-study interval calibration uses 8–14 September 2024. Tuning uses 15–21 September, and its earlier historical test uses 22 September–5 October. The source program partitions each period before constructing masks or fitting context, so no 19–20 September observations enter the 8–14 September calibration through a harmonic context window. None of these main-study periods overlaps the Phase 18 method-selection periods above.

S01, the supplied Potomac station analysis for 26 June–15 October 2024, documents a 0.79 ft correction associated with a power problem on 19–20 September. S02, the supplied 20 September visit note, labels visit times EST with offset −05:00. The documentary correction belongs to the tuning period. The archived API returns approved values; the audit does not subtract the 0.79 ft correction a second time or infer that approved readings constitute independently validated physical truth.

S01 gives calendar dates rather than precise UTC event endpoints. The sensitivity therefore uses whole-day screens, explicitly distinguishing UTC dates from the source-reported fixed offset. The original windows are removed without replacement; quantiles, normalizers, predictions and the threshold grid remain fixed.

| Screen and support rule | Removed Potomac tuning cases | MAIN tuning cases remaining | Cases accepted at 0.30 | High-error cases among accepted | Historical one-sided 95% CP upper bound | Selected threshold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original frozen reference | 0 | 360 | 176 | 5 | 0.05880 | 0.30 |
| UTC 19–20 September, target plus used linear endpoints | 16 | 344 | 160 | 5 | 0.06458 | 0.30 |
| UTC 19–20 September, target plus required four observations each side | 17 | 343 | 159 | 5 | 0.06498 | 0.30 |
| Union of UTC and source-offset calendar days, target plus required context | 19 | 341 | 157 | 5 | 0.06579 | 0.30 |

All nine combinations of the three calendar screens and three support definitions retained 0.30. The union screen is `[2024-09-19T00:00Z, 2024-09-21T05:00Z)`. These are post-hoc sensitivity results, not proof of exact event boundaries or a replacement primary analysis. The historical screening criterion uses normalized maximum error greater than 0.15 as its high-error definition; it differs from the May engineering tolerances in metres or feet. Clopper–Pearson calculations reproduce that historical rule but do not supply a population risk guarantee for dependent windows.

Source PDFs and request workbooks are not redistributed. The audit's documentary facts can be located using S01/S02 in the existing documentary source register; the numerical sensitivity is runnable from the public API archives and explicit calendar screens.

## Masking and model context

Every candidate gap is evaluated separately. Predictions for one gap exclude that gap's target observations, while observations used as targets by another independent replicate remain visible. The experiment therefore evaluates isolated missing intervals, not simultaneous masking of all scheduled gaps in a day.

PCHIP uses the four observations immediately before and the four immediately after the gap, eight total. Linear interpolation uses the nearest two bracketing endpoints. All candidates must meet the minimum four-per-side eligibility and same-segment checks. The harmonic comparator uses a linear trend and 12.42 h and 24 h sine/cosine terms fitted to up to 24 h on each side of the target, constrained by the same continuous segment and split. It falls back to linear interpolation when fewer than 20 context observations are available. No concealed target values enter the fit.

## Essential distinction between saved gate definitions

The reproduced Phase 19 MAIN rule uses the conservative multiplier `max(station, pooled)` and a tuned normalized halfwidth threshold of 0.30. A station multiplier with threshold 0.15 is a different, legacy diagnostic rule. The historical audit establishes the former's provenance and robustness to the event exclusion; it does not relabel the manuscript's existing 0.15 station-gate results. Both rules must be named accurately wherever their outputs are compared.

## Output map

- `phase18_raw_to_canonical_verification.csv`: raw source hashes and record-level value checks.
- `phase18_exact_periods.csv` and `phase18_continuous_segments.csv`: exact dates, counts, quartiles and discontinuities.
- `phase18_method_selection_verification.csv`, `phase18_training_method_scores.csv`: recovered method selection and training scores.
- `phase18_all_masked_case_predictions.csv`, `phase18_selected_case_predictions.csv`: all legacy development predictions.
- `phase19_source_integrity.csv`, `phase19_ea_overlap_audit.csv`, `phase19_split_coverage.csv`: Phase 19 provenance and split checks.
- `phase19_all_masked_case_predictions.csv`, `phase19_selected_case_predictions.csv`: complete historical case-level reconstruction results.
- `phase19_replayed_quantiles.csv`, `phase19_replayed_risk_screen_tuning.csv`, `frozen_numeric_verification.csv`: calibration and tuning reproduction checks.
- `potomac_event_excluded_cases.csv`, `potomac_event_tuning_grids.csv`, `potomac_event_sensitivity_summary.csv`: explicit post-hoc exclusion definitions and outcomes.
- `may_original_unit_error_verification.csv`: exact normalizer and physical-unit error consistency.
- `historical_audit_summary.json`: machine-readable completion checks and limitations.
