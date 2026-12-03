#!/usr/bin/env python3
"""Replay recovered Phase 18 and archived Phase 19; audit mentor questions 1–3.

Run from the repository root::

    python analysis/run_historical_audit.py --repo .

This wrapper imports the two unchanged archived implementations. It does not
replace their frozen outputs. The event-exclusion calculations are new,
post-hoc sensitivity analyses, not a new test cohort or a revised freeze.
Dependencies: numpy, pandas, scipy. No network calls or private PDFs are needed.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import zipfile
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd


def import_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv(frame, out, name):
    frame.to_csv(out / name, index=False, float_format="%.15g")


def raw_lookup(path, provider):
    """Index original API values by timestamp and within-station measure."""
    data = json.loads(path.read_text(encoding="utf-8"))
    result = {}
    if provider == "NOAA":
        for item in data["data"]:
            result[(pd.to_datetime(item["t"], utc=True), "")] = item["v"]
    elif provider == "USGS":
        for item in data["features"]:
            p = item["properties"]
            result[(pd.to_datetime(p["time"], utc=True), p["time_series_id"])] = p["value"]
    else:
        for item in data["items"]:
            uri = item["measure"].replace("http://", "https://")
            result[(pd.to_datetime(item["dateTime"], utc=True), uri)] = item["value"]
    return result


def verify_phase18_sources(root, canonical):
    rows = []
    for (provider, source_file), group in canonical.groupby(["provider", "source_file"], sort=True):
        path = root / "raw" / source_file
        if not path.is_file():
            raise FileNotFoundError(f"Missing original Phase18 source: {path}")
        digest = sha256(path)
        hashes = set(group.source_sha)
        if hashes != {digest}:
            raise AssertionError(f"Phase18 raw hash mismatch: {source_file}")
        lookup = raw_lookup(path, provider)
        for row in group.itertuples():
            key = "" if provider == "NOAA" else row.series.split("|", 2)[2]
            value = lookup[(row.timestamp, key)]
            if abs(float(value) - row.value) > 1e-12:
                raise AssertionError(f"Canonical/raw value mismatch: {row.record_id}")
        rows.append({"provider": provider, "source_file": source_file,
                     "source_sha256": digest, "canonical_rows_verified": len(group),
                     "sha256_match": True, "timestamp_measure_value_match": True})
    return pd.DataFrame(rows)


def phase18_dates(series):
    rows, segments = [], []
    for name, s in series.items():
        g = s["g"]
        for split, (lo, hi) in {
            "train_and_method_selection": (0, s["train_end"]),
            "phase18_legacy_calibration": (s["train_end"], s["cal_end"]),
            "phase18_legacy_test": (s["cal_end"], len(g)),
        }.items():
            z = g.iloc[lo:hi]
            q25, q75 = np.percentile(z.value, [25, 75])
            rows.append({"series": name, "provider": g.provider.iloc[0],
                         "station": g.station.iloc[0], "role": split,
                         "n_observed_records": len(z), "first_utc": z.timestamp.iloc[0],
                         "last_utc": z.timestamp.iloc[-1], "unit": g.unit.iloc[0],
                         "period_q25": q25, "period_q75": q75, "period_iqr": q75-q25,
                         "frozen_training_iqr": s["iqr"],
                         "split_by": "observed row count; no interpolation across missing slots"})
        for seg in np.unique(s["segment"]):
            z = g.loc[s["segment"] == seg]
            segments.append({"series": name, "segment": int(seg), "n": len(z),
                             "first_utc": z.timestamp.iloc[0], "last_utc": z.timestamp.iloc[-1]})
    return pd.DataFrame(rows), pd.DataFrame(segments)


def verify_numeric_table(actual, archived, keys, columns, atol=5e-10):
    joined = actual.merge(archived, on=keys, how="outer", suffixes=("_replayed", "_frozen"), indicator=True)
    if not joined._merge.eq("both").all():
        raise AssertionError(f"Different row identifiers in {keys}")
    result = []
    for col in columns:
        a, b = joined[col + "_replayed"], joined[col + "_frozen"]
        maximum = float(np.max(np.abs(a.to_numpy()-b.to_numpy())))
        if not np.allclose(a, b, rtol=0, atol=atol, equal_nan=True):
            raise AssertionError(f"Frozen reproduction failed: {col}, maximum difference {maximum}")
        result.append({"field": col, "n_comparisons": len(joined),
                       "maximum_absolute_difference": maximum, "absolute_tolerance": atol,
                       "passed": True})
    return result


def reporting_increment_rows(canonical, original):
    """Check serialized value increments, not sensor resolution or accuracy."""
    rows = []
    for (station, source_file), group in canonical[canonical.provider.eq("USGS")].groupby(["station", "source_file"]):
        lookup = raw_lookup(original / "raw" / source_file, "USGS")
        values = [lookup[(r.timestamp, r.series.split("|", 2)[2])] for r in group.itertuples()]
        rows.append({"period": "phase18_archive", "station": station,
                     "source_file": source_file, "n_values": len(values),
                     "all_exactly_two_decimal_strings": all(isinstance(v, str) and re.fullmatch(r"-?\d+\.\d{2}", v) for v in values),
                     "all_multiples_of_0_01_ft": all(Decimal(str(v)) % Decimal("0.01") == 0 for v in values),
                     "interpretation": "stored reporting increment; not certified instrument resolution/accuracy"})
    return rows


def other_reporting_increments(repo):
    rows = []
    def append(source, data, period):
        features = data.get("features", [])
        values = [r["properties"]["value"] for r in features]
        if not values:
            return
        rows.append({"period": period,
                     "station": features[0]["properties"]["monitoring_location_id"],
                     "source_file": source, "n_values": len(values),
                     "all_exactly_two_decimal_strings": all(isinstance(v, str) and re.fullmatch(r"-?\d+\.\d{2}", v) for v in values),
                     "all_multiples_of_0_01_ft": all(Decimal(str(v)) % Decimal("0.01") == 0 for v in values),
                     "interpretation": "stored reporting increment; not certified instrument resolution/accuracy"})
    with zipfile.ZipFile(repo / "analysis/P4_19_results_to_upload.zip") as archive:
        for name in archive.namelist():
            if re.search(r"raw/USGS/USGS-\d+_2024-.*page\d+\.json$", name):
                append(name, json.loads(archive.read(name)), "phase19_archive")
    for path in sorted((repo / "analysis/phase20_output/raw/USGS").glob("USGS-*_2025-*_page*.json")):
        append(str(path.relative_to(repo)), json.loads(path.read_text()), "may_2025_test_archive")
    return rows


def event_sensitivities(selected, module, out):
    """Drop existing tuning cases, never resample replacements or recalibrate.

    S01 identifies 19–20 September only, without precise event endpoints. S02
    explicitly labels its visit times EST (-05:00). We therefore report separate
    whole-day UTC and documented-offset screens, plus their conservative union.
    These screens do not assert the exact outage interval.
    """
    screens = {
        "utc_calendar_days": ("2024-09-19T00:00:00Z", "2024-09-21T00:00:00Z"),
        "source_est_calendar_days": ("2024-09-19T05:00:00Z", "2024-09-21T05:00:00Z"),
        "union_utc_and_source_est_days": ("2024-09-19T00:00:00Z", "2024-09-21T05:00:00Z"),
    }
    audit, summaries, grid_tables = [], [], []
    original_tune = selected[selected.split.eq("tune") & selected.provider.ne("EA")]
    _, baseline_grid, baseline_choices = module.risk_screen(selected.copy())
    base = baseline_grid[baseline_grid.group.eq("MAIN")].copy()
    base["screen"] = "none_frozen_reference"
    base["context_rule"] = "none"
    grid_tables.append(base)
    summaries.append({"screen": "none_frozen_reference", "context_rule": "none",
                      "excluded_potomac_tuning_cases": 0, "main_tuning_cases_remaining": len(original_tune),
                      "selected_main_threshold": baseline_choices["MAIN"],
                      "threshold_changed": False})
    # Every Potomac duration uses frozen linear interpolation: actual prediction
    # support is one endpoint on each side; eligibility required four per side.
    pot = selected[selected.station.eq("USGS-01646500") & selected.split.eq("tune")].copy()
    if set(pot.method) != {"linear"}:
        raise AssertionError("Update support audit if frozen Potomac selection changes")
    start = pd.to_datetime(pot.timestamp_start, utc=True)
    end = pd.to_datetime(pot.timestamp_end, utc=True)
    for label, (first, stop) in screens.items():
        low, high = pd.Timestamp(first), pd.Timestamp(stop)
        for rule, padding in [("target_only", 0), ("target_and_used_linear_endpoints", 15),
                              ("target_and_required_four_each_side", 60)]:
            hit = (start-pd.Timedelta(minutes=padding) < high) & (end+pd.Timedelta(minutes=padding) >= low)
            excluded = pot.loc[hit]
            remaining = selected[~selected.case_id.isin(excluded.case_id)].copy()
            _, grid, choices = module.risk_screen(remaining)
            grid = grid[grid.group.eq("MAIN")].copy()
            grid["screen"] = label
            grid["context_rule"] = rule
            grid_tables.append(grid)
            for row in excluded.itertuples():
                audit.append({"screen": label, "screen_first_utc_inclusive": first,
                              "screen_stop_utc_exclusive": stop, "context_rule": rule,
                              "case_id": row.case_id, "gap_minutes": row.gap_minutes,
                              "timestamp_start": row.timestamp_start, "timestamp_end": row.timestamp_end,
                              "method": row.method, "action": "exclude original tuning case without replacement"})
            summaries.append({"screen": label, "context_rule": rule,
                              "excluded_potomac_tuning_cases": len(excluded),
                              "main_tuning_cases_remaining": len(original_tune)-len(excluded),
                              "selected_main_threshold": choices["MAIN"],
                              "threshold_changed": choices["MAIN"] != baseline_choices["MAIN"]})
    csv(pd.DataFrame(audit), out, "potomac_event_excluded_cases.csv")
    csv(pd.DataFrame(summaries), out, "potomac_event_sensitivity_summary.csv")
    csv(pd.concat(grid_tables, ignore_index=True), out, "potomac_event_tuning_grids.csv")
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    repo = args.repo.resolve()
    out = args.output.resolve() if args.output else repo / "results/historical_audit"
    out.mkdir(parents=True, exist_ok=True)
    frozen = repo / "analysis/phase20_output/frozen_inputs"
    original = repo / "historical/phase18"
    p18 = import_module("phase18_reconstruction", frozen / "phase18_frozen_reconstruction_source.py")
    p19 = import_module("phase19_historical_replay", frozen / "phase19_frozen_evaluation_source.py")
    protocol = json.loads((frozen / "phase18_protocol.json").read_text())
    canonical = p18.load(original)
    sources = verify_phase18_sources(original, canonical)
    profiles, series = p18.series_profiles(canonical)
    dates, segments = phase18_dates(series)
    csv(sources, out, "phase18_raw_to_canonical_verification.csv")
    csv(dates, out, "phase18_exact_periods.csv")
    csv(segments, out, "phase18_continuous_segments.csv")
    csv(pd.DataFrame(reporting_increment_rows(canonical, original)), out, "phase18_reporting_increment.csv")
    csv(pd.DataFrame(other_reporting_increments(repo)), out, "phase19_and_may_reporting_increment.csv")
    cases = p18.create_cases(series, protocol)
    choices, training = p18.choose_methods(cases)
    adaptive, legacy_quantiles = p18.calibrated_intervals(cases, choices, protocol)
    archived_choices = pd.read_csv(frozen / "phase18_model_selection.csv")
    selection_comparison = choices.merge(archived_choices, on=["series", "gap_minutes"], how="outer",
                                         suffixes=("_replayed", "_frozen"), indicator=True)
    selection_comparison["same_method"] = selection_comparison.chosen_method_replayed.eq(selection_comparison.chosen_method_frozen)
    if not selection_comparison.same_method.all() or not selection_comparison._merge.eq("both").all():
        raise AssertionError("Phase18 method selection no longer matches the freeze")
    checks = verify_numeric_table(profiles, pd.read_csv(frozen / "phase18_series_profiles.csv"), ["series"], ["training_iqr"])
    oldq = pd.read_csv(frozen / "phase18_calibration_quantiles.csv")
    checks += verify_numeric_table(legacy_quantiles, oldq, ["gap_minutes"], ["quantile_multiplier"])
    csv(selection_comparison.drop(columns="_merge"), out, "phase18_method_selection_verification.csv")
    csv(training, out, "phase18_training_method_scores.csv")
    csv(cases, out, "phase18_all_masked_case_predictions.csv")
    csv(adaptive, out, "phase18_selected_case_predictions.csv")
    csv(legacy_quantiles, out, "phase18_replayed_legacy_quantiles.csv")
    # The archived Phase19 importer expects an EA overlap file in its baseline.
    # A temporary path adapts packaging only; original algorithm bytes stay fixed.
    with tempfile.TemporaryDirectory(prefix="phase19_replay_") as tmp:
        tmp = Path(tmp)
        (tmp / "baseline").mkdir()
        shutil.copyfile(original / "data/ea_2026_canonical.csv", tmp / "baseline/phase18_ea_2026_canonical.csv")
        p19.ROOT = tmp
        p19.ZIP = repo / "analysis/P4_19_results_to_upload.zip"
        observations, source_audit, overlap, manifest, plan = p19.read_evidence()
        methods = archived_choices.set_index(["series", "gap_minutes"]).chosen_method.to_dict()
        normalizers = profiles.set_index("series").training_iqr.to_dict()
        cases19, profiles19, splits19 = p19.create_cases(observations, methods, normalizers)
        selected19, quantiles19 = p19.add_interval_methods(cases19, oldq.set_index("gap_minutes").quantile_multiplier.to_dict())
        selected19, grid19, thresholds = p19.risk_screen(selected19)
    checks += verify_numeric_table(quantiles19, pd.read_csv(frozen / "phase19_interval_quantiles.csv"),
                                   ["series", "gap_minutes"], ["q_phase18_legacy", "q_phase19_pooled", "q_phase19_station", "q_phase19_conservative"])
    checks += verify_numeric_table(grid19, pd.read_csv(frozen / "phase19_risk_screen_tuning.csv"),
                                   ["group", "candidate_normalized_halfwidth"], ["tuning_accepted", "tuning_bad", "one_sided_95cp_upper"])
    for data, name in [(source_audit, "phase19_source_integrity.csv"), (overlap, "phase19_ea_overlap_audit.csv"),
                       (splits19, "phase19_split_coverage.csv"), (cases19, "phase19_all_masked_case_predictions.csv"),
                       (selected19, "phase19_selected_case_predictions.csv"), (quantiles19, "phase19_replayed_quantiles.csv"),
                       (grid19, "phase19_replayed_risk_screen_tuning.csv"), (pd.DataFrame(checks), "frozen_numeric_verification.csv")]:
        csv(data, out, name)
    event = event_sensitivities(selected19, p19, out)
    # This consistency check verifies original-unit mean errors against the exact
    # station normalizers. It does not convert between different station datums.
    may = pd.read_csv(repo / "analysis/verified_results/phase20_frozen_adaptive.csv")
    physical = []
    for name, g in may.groupby("series"):
        iqr = normalizers[name]
        if not np.allclose(g.iqr_training, iqr, rtol=0, atol=1e-12):
            raise AssertionError(f"May evaluation uses a different IQR: {name}")
        reconstructed_mae = g.normalized_mae * iqr
        if not np.allclose(g.mae, reconstructed_mae, rtol=0, atol=1e-10):
            raise AssertionError(f"MAE/IQR inconsistency: {name}")
        physical.append({"series": name, "station": g.station.iloc[0], "unit": g.unit.iloc[0],
                         "n_windows": len(g), "frozen_training_iqr": iqr,
                         "mean_mae_original_units": g.mae.mean(),
                         "mean_nmae": g.normalized_mae.mean(),
                         "nmae_times_exact_iqr": reconstructed_mae.mean(),
                         "maximum_absolute_mae_conversion_difference": np.max(np.abs(g.mae-reconstructed_mae)),
                         "normalizer_matches_frozen_training": True})
    csv(pd.DataFrame(physical), out, "may_original_unit_error_verification.csv")
    summary = {"analysis_kind": "archival reproduction plus post-hoc event sensitivity",
               "phase18_raw_canonical_values_verified": int(sources.canonical_rows_verified.sum()),
               "phase18_raw_files_verified": len(sources), "phase18_method_choices_reproduced": len(choices),
               "phase18_main_method_choices_reproduced": int(choices.series.str.startswith(("NOAA|", "USGS|")).sum()),
               "phase19_raw_files_verified": int(source_audit.verified.sum()),
               "phase19_raw_observations": len(observations), "phase19_selected_windows_all_splits": len(selected19),
               "phase19_frozen_thresholds_reproduced": thresholds,
               "all_event_exclusion_thresholds_unchanged": all(not r["threshold_changed"] for r in event),
               "limitations": ["Archived approved readings are not independently verified physical water levels.",
                               "The 0.01 ft check concerns serialized reporting increments, not sensor accuracy.",
                               "S01 gives event dates but not exact UTC endpoints; calendar-day exclusion screens are sensitivities.",
                               "The 0.79 ft documentary correction is not subtracted again from already archived approved readings.",
                               "Phase18 and Phase19 legacy development results are not a new independent May test cohort.",
                               "Clopper–Pearson screening reproduces the historical rule; dependent windows do not establish a population risk guarantee."]}
    (out / "historical_audit_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
