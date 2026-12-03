#!/usr/bin/env python3
"""Independent arithmetic/source checks for the additional-period outputs.

This verifier uses preserved inputs and result records. It does not refit,
change, or select a result. It verifies actual source values for every retained
observation, confirms that grid alignment only selects existing records, checks
gate arithmetic for every case, and independently replays persistence and linear
predictions using the retained observations at the specified timestamps.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import run_additional_period as original
import run_additional_period_cadence as amended


def run(repo, data, results):
    original.verify_freeze(repo, data)
    amendment = amended.check_amendment(repo, data)
    checks = []
    def check(name, passed, detail=""):
        passed = bool(passed)
        checks.append({"check": name, "passed": passed, "detail": detail})
        if not passed: raise AssertionError(name+": "+detail)
    manifest = json.loads((data/"acquisition_manifest.json").read_text())
    check("all_monthly_acquisitions_complete", manifest["status"] == "COMPLETE" and manifest["tasks_completed"] == 35 and not manifest["errors"])
    check("initial_freeze_before_acquisition", json.loads((data/"design/FREEZE_MANIFEST.json").read_text())["frozen_utc"] < manifest["started_utc"])
    raw = {}
    for e in manifest["entries"]:
        p = data/e["file"]
        check("raw_hash_"+e["task_id"], original.digest(p) == e["sha256"] and p.stat().st_size == e["bytes"])
        d = json.loads(p.read_text())
        rr = d["data"] if e["provider"] == "NOAA" else d["features"]
        raw[e["file"]] = (e, rr)
    modes = {}
    for mode in ["aligned", "strict"]:
        out = results/f"additional_period_{mode}"
        observations = pd.read_csv(out/"canonical_observations.csv.gz", dtype={"station": str, "time_series_id": str}, float_precision="round_trip", low_memory=False)
        observations["timestamp"] = pd.to_datetime(observations.timestamp, utc=True)
        cases = pd.read_csv(out/"case_scores.csv", dtype={"station": str}, float_precision="round_trip", low_memory=False)
        excluded = pd.read_csv(out/"excluded_windows.csv")
        meta = json.loads((out/"run_summary.json").read_text())
        modes[mode] = (observations, cases)
        check(mode+"_amendment_before_scoring", amendment["frozen_utc"] < meta["evaluated_utc"])
        check(mode+"_case_accounting", cases.case_id.nunique()+len(excluded) == 4280)
        check(mode+"_all_methods_same_cases", len(cases) == 7*cases.case_id.nunique() and cases.groupby("case_id").policy.nunique().eq(7).all())
        check(mode+"_no_duplicate_case_policy", not cases.duplicated(["case_id", "policy"]).any())
        check(mode+"_no_duplicate_source_identity", observations.record_id.is_unique and not observations.duplicated(["series", "timestamp"]).any())
        check(mode+"_nmae_arithmetic", np.allclose(cases.nmae, cases.mae/cases.iqr_training, atol=1e-12, rtol=1e-10))
        check(mode+"_nrmse_arithmetic", np.allclose(cases.nrmse, cases.rmse/cases.iqr_training, atol=1e-12, rtol=1e-10))
        check(mode+"_halfwidth_arithmetic", np.allclose(cases.halfwidth, cases.visible_scale*cases.q_conservative, atol=1e-12, rtol=1e-10))
        check(mode+"_coverage_arithmetic", ((cases.max_abs_error <= cases.halfwidth+1e-12) == cases.covered).all())
        check(mode+"_acceptance_arithmetic", ((cases.halfwidth/cases.iqr_training <= .30) == cases.accepted).all())
        check(mode+"_primary_exceedance_arithmetic", ((cases.max_abs_error > np.where(cases.provider.eq("NOAA"), .05, .10)) == cases.over_primary).all())
        # Recheck every retained value against its indexed raw response entry.
        source_matches = 0
        for fname, group in observations.groupby("source_file"):
            entry, records = raw[fname]
            selected = [records[int(i)] for i in group.source_row_index]
            if entry["provider"] == "NOAA":
                vals = np.array([float(r["v"]) for r in selected])
                times = pd.to_datetime([r["t"] for r in selected], utc=True)
                ok_quality = all(r.get("q") == "v" and r.get("f") == "0,0,0,0" for r in selected)
            else:
                vals = np.array([float(r["properties"]["value"]) for r in selected])
                times = pd.to_datetime([r["properties"]["time"] for r in selected], utc=True)
                ok_quality = all(r["properties"].get("approval_status") == "Approved" and r["properties"]["time_series_id"] == original.TSIDS[entry["station"]] and r["properties"]["unit_of_measure"] == "ft" for r in selected)
            check(mode+"_source_values_"+entry["task_id"], np.array_equal(vals, group.value.to_numpy()) and np.array_equal(times.asi8, pd.DatetimeIndex(group.timestamp).asi8) and ok_quality)
            source_matches += len(group)
        check(mode+"_all_retained_observations_source_matched", source_matches == len(observations), str(source_matches))
        # Independently reconstruct simple methods without calling the engine.
        lookup = {s: g.set_index("timestamp").value for s, g in observations.groupby("series")}
        baseline_checked = 0
        for r in cases[cases.policy.isin(["linear", "persistence"])].itertuples():
            step = 6 if r.provider == "NOAA" else 15
            start = pd.Timestamp(r.timestamp_start)
            t = pd.date_range(start, periods=r.gap_samples, freq=f"{step}min")
            series = lookup[r.series]
            truth = series.loc[t].to_numpy(float)
            left, right = float(series.loc[start-pd.Timedelta(minutes=step)]), float(series.loc[start+pd.Timedelta(minutes=r.gap_minutes)])
            pred = np.repeat(left, r.gap_samples) if r.policy == "persistence" else np.linspace(left, right, r.gap_samples+2)[1:-1]
            error = np.abs(pred-truth)
            if not np.allclose([error.mean(), np.sqrt(np.mean(error**2)), error.max()], [r.mae, r.rmse, r.max_abs_error], atol=1e-10, rtol=1e-10):
                raise AssertionError(mode+" independent baseline score "+r.case_id)
            expected_scale = max(.025*r.iqr_training, .05*r.iqr_training+.5*abs(right-left))
            if not np.isclose(expected_scale, r.visible_scale, atol=1e-12, rtol=1e-10): raise AssertionError("Visible scale mismatch")
            baseline_checked += 1
        check(mode+"_independent_persistence_linear_replay", baseline_checked == 2*cases.case_id.nunique(), str(baseline_checked))
        invariance = pd.read_csv(out/"hidden_target_invariance_checks.csv")
        check(mode+"_hidden_target_erasure_invariance", invariance.unchanged_after_hidden_values_erased.all(), str(len(invariance)))
        actual = cases.groupby(["policy", "station"]).nmae.mean().groupby("policy").mean()
        saved = pd.read_csv(out/"method_gate_summary.csv").set_index("policy").nmae_equal_station
        check(mode+"_station_weighting", np.allclose(actual.loc[saved.index], saved, atol=1e-12, rtol=1e-10))
    aligned, strict = modes["aligned"][0], modes["strict"][0]
    matched = aligned.merge(strict, on="record_id", suffixes=("_aligned", "_strict"), validate="one_to_one")
    check("alignment_is_exact_value_preserving_subset", len(matched) == len(aligned) and np.array_equal(matched.value_aligned, matched.value_strict) and (matched.timestamp_aligned == matched.timestamp_strict).all())
    step = np.where(aligned.provider.eq("NOAA"), 6, 15)
    check("aligned_timestamps_on_original_grid", ((aligned.timestamp.dt.minute.to_numpy()%step)==0).all() and aligned.timestamp.dt.second.eq(0).all() and aligned.timestamp.dt.microsecond.eq(0).all())
    c = modes["aligned"][1].merge(modes["strict"][1], on=["case_id", "policy"], suffixes=("_aligned", "_strict"), validate="one_to_one")
    common = c[c.station_aligned.ne("USGS-01646500")]
    check("other_four_stations_unchanged_between_modes", np.array_equal(common.nmae_aligned, common.nmae_strict) and np.array_equal(common.accepted_aligned, common.accepted_strict))
    output = results/"additional_period_verification_checks.csv"
    pd.DataFrame(checks).to_csv(output, index=False)
    print(json.dumps({"checks": len(checks), "all_passed": all(c["passed"] for c in checks), "output": str(output)}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--data-dir", type=Path)
    p.add_argument("--results", type=Path)
    a = p.parse_args(); repo = a.repo.resolve()
    run(repo, (a.data_dir or repo/"additional_data/june_december_2025").resolve(), (a.results or repo/"results").resolve())
