# Paper 4 - Phase 20: Frozen independent-season evaluation protocol

**Protocol version:** P4-20-1.0, prepared on 2026-11-09 *before Phase 20 measurements have been downloaded or examined*. This is a local, hash-preserved plan, NOT an externally registered preregistration. Original Phase 18/19 results remain unchanged.

## 1. Research question and inference target

Test whether the Phase 18 selected reconstruction procedure and Phase 19 calibrated interval/abstention rules retain their performance on a different season (May 2025), compared with standard interpolation baselines, on five previously studied station-specific water-level series. This is **retrospective filling of artificial gaps in observed series**, not a nowcasting, flood warning, physical instrument calibration, or reconstruction of naturally absent truth.

## 2. Source and sealed dates

- **Sealed evaluation:** 2025-05-01 00:00 through 2025-05-30 23:59:59 UTC. All 30 days are test; none may be used to refit method selection, interval calibration, gate thresholds, error thresholds, or select a reporting subperiod.
- NOAA: 8518750, 8724580, 9414290; 6-minute observed `water_level` in metres relative to each station's **own MSL**. API: `datum=MSL`, `units=metric`, `time_zone=gmt`, `product=water_level`, `format=json`.
- USGS: USGS-01491000 and USGS-01646500; continuous `parameter_code=00065` (gage height), generally feet relative to each station's **own gage zero**; preserve `timeseries_id`, unit, approval, qualifier, original observation ID.
- NOAA and USGS station and series metadata must be archived with the measurements; raw JSON response SHA-256, URL and retrieval time must be preserved.
- The Environment Agency is **not** included in this historical-season confirmation: its near-real-time API is not an equivalent historical archive for May 2025. Previous EA results remain supplementary and no three-provider confirmation claim is allowed.
- Missing/flagged/unapproved records, unit/datum changes, parameter conflicts and duplicate series must be audited before scoring. Do not silently merge measurement series at the same location or interpolate across real archive gaps.

## 3. Locked source artifacts and methods

The `frozen_inputs/` folder contains byte-identical Phase 18/19 method-selection CSV, original training-IQR profiles, conformal calibration quantiles, Phase 19 risk-grid results, original method source code and the Phase 18 settings. File SHA-256 values appear in `FROZEN_CONFIG.json`. These files must NOT be modified after acquiring Phase 20 data. The original phase-specific code is archived as evidence, not guaranteed to run standalone without its earlier datasets and Python dependencies.

- Benchmarks: persistence, linear interpolation, PCHIP, harmonic least squares and the **Phase 18 frozen per-series x duration selection**. The selection is not a new estimator.
- Durations: 30, 60, 180 and 360 minutes, all exact multiples of 6 and 15 minutes.
- Candidate missing-window start times per day (UTC): 02:00 for 30 min; 07:00 for 60 min; 12:00 for 180 min; 17:00 for 360 min. Exactly one candidate per station x duration x UTC day, for 30 days, giving **600 planned candidate windows**, subject to independent eligibility checks. Never fabricate missing observations to fill the planned window count.
- A valid candidate requires all masked target readings and required visible context to exist at the expected cadence, matching the same station, series, unit, datum and parameter, without unapproved quality flags or natural gaps. Left boundary = one sampling interval before the gap; right boundary = at gap end. Keep 4 available context readings each side for method compatibility. The whole window and context must lie within May 1-30 UTC. Keep every excluded candidate with a reason.
- Retrospective predictions must be made without feeding any masked truth into prediction, scale calculation, model selection or gating. Truth is used only to calculate errors after predictions have been frozen for the case.
- Use original Phase 18 training-IQR values, not recomputed 2025 IQRs. Never compare raw errors across different local datums or units.

## 4. Frozen uncertainty and abstention

- Nominal target interval: 90% **whole-gap** empirical coverage, based on the maximum absolute error within each masked gap. No unconditional conformal guarantees for serially dependent observations are claimed.
- Evaluate the previously frozen **Phase 18 legacy**, **Phase 19 pooled**, **Phase 19 station-specific** and **Phase 19 conservative** gap-specific quantiles from the archived `phase19_interval_quantiles.csv`. Interval half-width = frozen quantile x original `scale_from_visible` calculated without masked readings.
- Evaluate the Phase 19 pooled risk-screen using its **already selected MAIN threshold 0.30** on *normalized conservative interval half-width*, with no retuning on 2025 data. This follows the Phase 19 one-sided development calculation but offers no station-conditional risk guarantee.
- For the original Phase 19 rule, retain the 0.15 x Phase 18 IQR limit as a **legacy diagnostic only**.
- New **illustrative fixed-unit stress tolerances** (not operator-approved requirements, reference-instrument accuracy, or claims of instrument resolution): primary NOAA 0.05 m, USGS 0.10 ft; secondary NOAA 0.10 m, USGS 0.20 ft. For each gate and station report the proportion of accepted windows exceeding each threshold in *maximum absolute error*, and report accepted counts. Do not change tolerances after seeing 2025 outcomes.
- The saved Phase 19 gates use the original IQR-based normalized half-width. Do not silently redefine gate acceptance using the new fixed-unit tolerances; report fixed-unit errors as **additional evaluation metrics**.

## 5. Metrics, dependence and comparison

For each of the five series and four durations, report number planned/eligible/excluded, absolute-unit MAE and RMSE, maximum error, frozen-IQR normalized MAE, 90% full-gap interval coverage, normalized and absolute interval width, accepted fraction, high-error fraction among accepted for both illustrative tolerances, and number of stations with nonzero output. Report a method's improvement against PCHIP both overall and by station: do not only present pooled performance.

Gaps are from one candidate per duration per station x UTC day and may be temporally dependent across days. Aggregate by station first, then across five stations. Provide descriptive paired **station-day block** uncertainty (seed `20261109`, contiguous five-day blocks, 2,000 replicates); do not call it a design-based representative population confidence interval.

## 6. Predeclared decision points, not automatic publication clearance

The method has a potentially useful confirmation only if (i) frozen adaptive error is no worse than PCHIP in at least 4 of 5 stations, (ii) overall whole-gap interval coverage >= 90% and per-station coverage is disclosed, (iii) at least 4 of 5 stations have >= 20% accepted eligible windows under the station gate, and (iv) each of those stations has <= 10% observed primary-threshold exceedances among accepted windows, with an adequate denominator and limitations on temporal dependence stated. These are exploratory engineering criteria, not regulatory limits or formal hypothesis tests. **Even passing them does not make the study publication-ready** without novelty review, meaningful application-relevant risk tolerances, and scrutiny of external generalizability. Failing any criterion must be reported without retuning or cherry-picking windows.

## 7. What acquisition does and does not do

The Windows downloader **only** archives May 2025 original public JSON, source URLs, retrieval timestamps, hashes, basic structural checks and errors. It must not access Phase 20 true readings for model tuning or run any experiment. After upload, check the returned data against this frozen plan and the Phase 18/19 method snapshots. No conclusion about 2025 performance is made in advance.

Official documentation:
- NOAA data API: https://api.tidesandcurrents.noaa.gov/api/dev
- NOAA metadata API: https://api.tidesandcurrents.noaa.gov/mdapi/prod/
- USGS continuous OGC API: https://api.waterdata.usgs.gov/docs/ogcapi/
- USGS OGC migration: https://api.waterdata.usgs.gov/docs/ogcapi/migration/
