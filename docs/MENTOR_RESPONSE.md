# Response to the mentor's comments

The manuscript and accompanying research package have been revised against the archived observations, recovered historical inputs, executable source, and case-level results. The factual questions have been investigated rather than resolved by wording alone. Several additional analyses have also been completed. The remaining extensions are stated explicitly below.

## A reporting correction identified during the audit

The retained local protocol specifies equal station weights and the MAIN uncertainty rule: the conservative multiplier `max(station, pooled)` with a normalized half-width allowance of 0.30. The previous reporting path instead used equal gap weights and the station-only multiplier with allowance 0.15. The latter is a different, legacy diagnostic rule.

The revised manuscript now reports the protocol-consistent results as the main May analysis and preserves the previous results as an explicitly identified sensitivity. This changes adaptive/PCHIP mean NMAE from 0.06235/0.08638 to **0.06052/0.08366**, a **27.66%** reduction with equal station weights. MAIN covers **558/576** windows and accepts **293/576**, compared with the previous legacy counts of 541 and 258. These are corrected summaries and application of the preserved MAIN rule; the original observations, point predictions, frozen source, and previously reported files have not been rewritten. The discrepancy and its retrospective discovery are disclosed.

Evidence: `results/revision/`, the unchanged `analysis/phase20_output/PROTOCOL_FROZEN.md`, and `docs/HISTORICAL_AUDIT.md`.

## 1. Choptank IQR, development periods, reporting increment, and physical units

The original Phase 18 raw and canonical inputs have been recovered, and the original selection procedure has been rerun. Its first half of observed rows defines both method selection and the fixed IQR. The exact main-study training periods are:

| Series | Training records | First timestamp, UTC | Last timestamp, UTC | IQR |
| --- | ---: | --- | --- | ---: |
| NOAA Battery | 840 | 1 September 2024 00:00 | 4 September 2024 11:54 | 0.95825 m |
| NOAA Key West | 840 | 1 September 2024 00:00 | 4 September 2024 11:54 | 0.24025 m |
| NOAA San Francisco | 840 | 1 September 2024 00:00 | 4 September 2024 11:54 | 0.84200 m |
| USGS Choptank | 336 | 1 September 2024 00:00 | 4 September 2024 11:45 | 0.04000 ft |
| USGS Potomac | 782 | 16 August 2024 00:00 | 29 August 2024 20:00 | 0.48000 ft |

Thus Choptank's 0.04 ft is a short, low-variability training-period IQR, not an annual river-stage statistic. Potomac's archive is discontinuous, and the row-count partition does not fill missing dates. The manuscript now gives the exact dates and acknowledges the limited normalization period.

The archived USGS value strings use 0.01 ft reporting increments, including the May archive. The text now distinguishes this serialization/reporting increment from independently established instrument resolution or accuracy. The recovered IQRs match every May normalizer; the original-unit adaptive MAEs are 0.035819 m, 0.015613 m, 0.024535 m, 0.006177 ft, and 0.007996 ft for Battery, Key West, San Francisco, Choptank, and Potomac respectively. Those conversions were checked against the saved case errors.

Evidence: `results/historical_audit/phase18_exact_periods.csv`, the reporting-increment audits, `may_original_unit_error_verification.csv`, and the revised Table 1 and Section 4.2.

## 2. September calibration, method-selection overlap, and the Potomac power event

Phase 19 interval calibration uses **8–14 September 2024**, tuning uses **15–21 September**, and its historical evaluation uses **22 September–5 October**. The source code creates these partitions before constructing masks or model context. Consequently, the 19–20 September event does not enter interval calibration through either target values or harmonic context. These periods also do not overlap the recovered main-study method-selection periods.

The event does fall in the tuning period. We added a post-hoc exclusion sensitivity using three explicit calendar screens and three target/context support definitions. Removing event-overlapping Potomac cases without replacement retained the MAIN threshold **0.30 in all nine combinations**. For example, excluding the union of the UTC and source-offset calendar days with required context removes 19 Potomac tuning cases; 341 MAIN cases remain, 157 are accepted at 0.30, and five exceed the historical normalized-error criterion. The corresponding historical one-sided Clopper–Pearson upper bound is 0.06579, compared with 0.05880 originally. These bounds reproduce the archived screening rule; they are not a population guarantee for dependent windows.

The supplied S01 analysis describes the 0.79 ft correction, while S02 gives an EST −05:00 visit offset. Exact UTC event endpoints are not established, which is why the sensitivity uses disclosed whole-day screens. The archived API values are approved; the audit does not subtract 0.79 ft again.

Evidence: `results/historical_audit/potomac_event_sensitivity_summary.csv`, `potomac_event_excluded_cases.csv`, and `potomac_event_tuning_grids.csv`.

## 3. Independent masking and PCHIP context

Each artificial gap is masked and evaluated separately. A reading that is concealed in another independent replicate remains visible when reconstructing the current gap. The study therefore assesses isolated gaps, rather than simultaneous masking of every scheduled gap in a day.

PCHIP uses **four observations before and four after**, eight total. All methods must satisfy the common four-per-side eligibility requirement. The harmonic method uses a trend and 12.42 h/24 h sine and cosine terms, fitted to up to **24 h on each side** within the same continuous segment and data split; fewer than 20 available context observations triggers its preserved linear fallback. The revised methods describe these details, and hidden-target-erasure checks provide implementation evidence against use of concealed values.

## 4. Original acquisition and freeze chronology

The retained local protocol is dated **9 November 2026**. Its request plan records creation at **10:59:30.110099 UTC**, with the matching configuration hash; the first archived response records retrieval at **10:59:31.410987 UTC**. These internal records support the ordering of that configuration and acquisition run.

They do **not** establish the first time any investigator downloaded or examined May 2025 data, and hashes alone do not establish an externally verified creation time. The manuscript no longer claims independently established first-exposure blinding or external preregistration. It describes chronological separation of observation periods and the documented internal execution sequence, with the later reporting correction disclosed.

## 5. Repository contents and reproducibility

The accompanying GitHub-ready package now has a command-level README, a manuscript-to-output map, fixed reference results, a tested software-environment file, file-integrity verification, and an offline reproduction runner. It contains the May API archives, recovered Phase 18 inputs, Phase 19 archive, frozen source/configuration files, new revision analyses, all 35 additional-period API responses, case-level results, exclusions, and provenance outputs.

Two limits are explicit. First, the **original Phase 21 execution scripts were not recovered**. The released implementation independently reconstructs the exploratory method-specific calculations from the surviving specifications and inputs and checks them against saved results; it is not presented as the original source code. Second, the original documentary sources S01–S09 are not publicly redistributed. The public Phase 22 replay uses structured, source-linked derived inputs and reproduces the policy decisions; independent rechecking of documentary extraction requires authorized access to those originals.

The package is ready to place at the repository root. This response does not imply that the existing anonymous web mirror has already been updated; it must be refreshed from the delivered package before the revised availability statement is relied on for submission.

Evidence/navigation: `README.md`, `docs/PIPELINE_COMMANDS.md`, `docs/MANUSCRIPT_RESULTS_MAP.md`, `docs/DATA_CODE_AVAILABILITY.md`, and `phase22/README.md`.

## 6. Official NOAA tides plus a non-tidal residual

Implemented as an additional post-hoc comparator on the **same 360 coastal May windows**. The code adds official NOAA six-minute tide predictions to a linear interpolation of the two immediately visible boundary residuals. Concealed readings do not determine the residual.

Mean NMAE is **0.01909**, compared with **0.04384** for the adaptive selector, **0.03560** for local trend, **0.07845** for PCHIP, and **0.06553** for the simplified harmonic fit on those same coastal cases. The manuscript now states this stronger comparator's advantage and limits the numerical-estimator claim. The original harmonic model's poor five-station aggregate is also distinguished from its better coastal-only performance. The NOAA product was retrieved during revision; no historical forecast vintage or calibrated acceptance policy for this added comparator is claimed.

Evidence: `analysis/run_noaa_residual_baseline.py` and `results/noaa_residual/`.

## 7. Concentration of the original gain in six-hour gaps

The revised results state this directly. With equal station weights, six-hour adaptive/PCHIP NMAEs are **0.08785/0.18406**. Across the combined 30–180 minute schedules, adaptive/PCHIP means are **0.05149/0.05026**, so the adaptive selector is about **2.4% worse** there. The corresponding old equal-gap figures are 0.05289/0.05156, about 2.6% worse. Adaptive is slightly better at 30 and 60 minutes separately, but worse at 180 minutes; a uniform short-gap advantage is not claimed.

The six-hour contribution exceeds the net aggregate gain because the shorter schedules offset part of it. Duration is also tied to fixed UTC start time in the original schedule. The crossed-start analysis remains a post-hoc sensitivity using the same May observations.

## 8. Additional June–December 2025 evaluation with local trend among candidates

Completed at the same five stations. The expanded selector includes the fixed local-trend smoother (λ = 20; up to 48 observations on each side), with choices based only on the original **234 training windows** and uncertainty coefficients based on the original **8–14 September 2024 calibration masks**. Removing local trend reproduces all 20 original choices. The inherited 0.30 allowance was retained, without retuning it against the additional-period results.

The design, choices, calibration, schedule, bootstrap, and code were recorded at **12:36:11.896762 UTC on 3 December 2026**, before acquisition began at 12:36:20.685847 UTC. Source inspection identified Potomac's change to five-minute observations. A source-QA amendment was fixed at **12:39:40.593669 UTC, before scoring**: the amended analysis selects actual approved readings on the original 15-minute grid, without averaging or interpolation. The original strict-cadence execution is retained separately. These internal records do not establish external preregistration or first-ever non-exposure; the text calls this a newly acquired additional retrospective period.

The amended analysis has **4,198/4,280 eligible windows**. Equal-station mean NMAE is **0.04322** for the expanded selector, **0.06999** for PCHIP, **0.04976** for the original selector, and **0.04539** for fixed local trend. This is a 38.3% reduction relative to PCHIP. Expanded-selector envelopes cover **4,124/4,198** windows and accept **2,281/4,198**; accepted coverage is **2,211/2,281 (96.93%)**. The strict sensitivity retains the aggregate ordering but has only 47 eligible Potomac windows, all in June.

Month, station, duration, and paired five-day block summaries are included. Fixed local trend performs better in December, and Choptank accepted coverage remains only **127/171 (74.27%)**. The paper reports both limitations rather than implying uniform superiority or adequate conditional calibration.

Evidence: `additional_data/june_december_2025/README.md`, its preserved design/amendment records, and `results/additional_period_aligned/` and `results/additional_period_strict/`.

## 9. Choptank scale and allowance sensitivity

We added an explicit diagnostic and sensitivity. The legacy gate's allowed half-width is **0.15 × 0.04 = 0.006 ft**. Even when the two boundary values are equal, its half-width lower bounds at 30, 60, 180, and 360 minutes are **0.02, 0.01, 0.01, and 0.05 ft**, respectively. Complete abstention under that rule is therefore structural.

The implemented sensitivity floors the **allowable half-width** at the observed 0.01 ft reporting increment, keeping predictions, interval coefficients, and actual interval widths unchanged. It accepts **28/120** Choptank windows, but only **16/28 (57.1%)** are covered. A 0.01 ft floor on the existing 0.04 ft IQR would leave that normalizer unchanged. Increasing the uncertainty-scale floor with fixed coefficients would widen intervals and cannot by itself improve acceptance; it is a different intervention. We have not inferred instrument accuracy from reporting increments or replaced the frozen rule with an unvalidated recalibration. The corrected MAIN gate also accepts 28 Choptank windows and exposes the same conditional-coverage limitation.

Evidence: `results/revision/choptank_allowance_floor_sensitivity.csv` and `choptank_gate_lower_bounds.csv`.

## 10. Distributional results, paired wins, bootstrap intervals, and RMSE

Table 4 now reports equal-station mean NMAE with descriptive block-bootstrap intervals, pooled median, pooled 90th percentile, and paired wins against PCHIP. The adaptive selector has **192 wins, 281 ties, and 103 losses** out of 576 cases (absolute difference ≤10⁻¹² defines a tie). Its median/P90 are approximately **0.02820/0.18208**, compared with **0.02910/0.25000** for PCHIP. Supplementary outputs include distributional and paired-difference intervals, original-unit MAE/RMSE/maximum error, and NRMSE.

The May bootstrap retains the historical seed and 2,000 replicates, with six five-day blocks and explicit station-weighting/dependence alternatives. Intervals are descriptive for these stations and this month. RMSE/NRMSE definitions are retained because corresponding results are now supplied. Missing original May local-trend RMSE fields are not fabricated; the new additional-period execution calculates RMSE directly for all seven policies.

Evidence: `results/revision/method_summary.csv`, `table4_distribution_intervals.csv`, `bootstrap_summary_extended.csv`, and the original-unit/NRMSE supplementary tables.

## 11. Coverage after selection and accepted-only calibration

The previous legacy comparison is retained: **238/258 (92.2%)** accepted windows covered, versus **303/318 (95.3%)** rejected windows. Under corrected MAIN, the figures are **275/293 (93.9%)** and **283/283 (100%)**. MAIN accepted-window coverage averaged equally across stations is only **89.6%**, and Choptank is particularly weak at **16/28 (57.1%)**. These quantities are now reported separately from all-window coverage, alongside selected errors and issuance.

**Accepted-only recalibration has not been implemented as a replacement policy.** Changing coefficients changes which cases are accepted, so it requires a separate, fully specified historical calibration/tuning procedure and a further evaluation. The current revision diagnoses the conditional-coverage failure and keeps the original frozen rules; it does not claim to have solved conditional calibration. The additional-period results also retain and disclose the Choptank limitation.

## 12. Full-year, new-station, realistic-mask, and flow/storm evaluation

**Partly addressed, with the remaining scope explicit.** The June–December addition substantially extends temporal coverage, but the complete numerical evidence still comprises May and seven additional months at the same five series. It is not a 12-month cohort, and no new stations or independently characterized flow/storm-surge strata have been added. The artificial evaluation keeps the documented schedules; the natural-gap demonstration below does not replace a scored experiment using masks sampled from a validated outage distribution.

These larger external-validity studies remain future work. The manuscript no longer implies that this release establishes those properties.

## 13. Applying the procedure to actual Potomac gaps

Implemented with an explicit decision ledger and provenance export. The archive has **118 missing sampling slots in 82 consecutive runs**, rather than 118 separate outage episodes: 59 runs of 15 minutes, 14 of 30 minutes, seven of 45 minutes, one of 60 minutes, and one of 90 minutes.

Applying the frozen duration support and required observed context makes only **one 30-minute run** eligible. Its two estimates pass MAIN. The remaining **116 slots are deferred**: 86 have unsupported durations and 30 have insufficient context. Outputs preserve observed/estimated status, series identity, units/reference, source hashes, visible boundaries, method, interval, and the reason for every issue/defer decision. No error, empirical coverage, or verified physical accuracy is assigned to the naturally absent readings, whose truth is unavailable.

Evidence: `analysis/run_natural_outage_demo.py` and `results/natural_outages/`, particularly `outage_decisions.csv`, `outage_provenance.jsonl`, and `record_with_explicit_estimate_flags.csv`.

## Submission interpretation

The revision resolves the verifiable development-period, masking, chronology, normalization, and repository-description questions, corrects the reporting/protocol mismatch, and adds the requested feasible numerical analyses. Its defensible contribution is a reproducible retrospective reconstruction and evidence-handling workflow with openly reported accuracy, issuance, and conditional-coverage limits. The remaining optional work is accepted-only recalibration and broader external evaluation; original Phase 21 source recovery and independent physical/documentary adjudication are also explicitly unresolved.
