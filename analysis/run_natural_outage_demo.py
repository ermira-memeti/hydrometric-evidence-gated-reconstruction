#!/usr/bin/env python3
"""Traceable, post-hoc application to genuine missing Potomac slots in May 2025.

No hidden observed truth exists for these slots. Error and empirical coverage are
therefore undefined. Only 30/60-minute runs matching the frozen duration support
can be attempted; unsupported 15/45/90-minute runs are explicitly deferred.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "analysis" / "phase20_output"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "natural_outages")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    config = json.loads((DATA / "FROZEN_CONFIG.json").read_text())
    manifest = json.loads((DATA / "acquisition_manifest.json").read_text())
    for name, digest in config["frozen_input_sha256"].items():
        if sha(DATA / "frozen_inputs" / name) != digest:
            raise ValueError(f"Frozen input hash mismatch: {name}")
    rows = []
    sources = []
    for entry in manifest["entries"]:
        if entry.get("station") != "USGS-01646500" or entry["kind"] != "continuous":
            continue
        path = DATA / entry["file"]
        if sha(path) != entry["sha256"]:
            raise ValueError(f"Source hash mismatch: {path.name}")
        sources.append({"path": entry["file"], "sha256": entry["sha256"], "url": entry["url"]})
        for feature in json.loads(path.read_text())["features"]:
            r = feature["properties"]
            if r["approval_status"] != "Approved" or r["parameter_code"] != "00065" or r["unit_of_measure"] != "ft":
                raise ValueError("This demonstrator expects only approved Potomac stage records.")
            rows.append({"timestamp": pd.Timestamp(r["time"]), "value": float(r["value"]),
                         "record_id": feature["id"], "source_sha256": entry["sha256"],
                         "source_file": entry["file"], "time_series_id": r["time_series_id"]})
    observed = pd.DataFrame(rows).sort_values("timestamp").set_index("timestamp")
    if observed.index.has_duplicates:
        raise ValueError("Duplicate archived timestamps")
    series = "USGS|USGS-01646500|" + str(observed.time_series_id.iloc[0])
    profiles = pd.read_csv(DATA / "frozen_inputs/phase18_series_profiles.csv").set_index("series")
    iqr = float(profiles.loc[series, "training_iqr"])
    qs = pd.read_csv(DATA / "frozen_inputs/phase19_interval_quantiles.csv")
    qs = qs.loc[qs.series.eq(series)].set_index("gap_minutes")
    methods = pd.read_csv(DATA / "frozen_inputs/phase18_model_selection.csv")
    methods = methods.loc[methods.series.eq(series)].set_index("gap_minutes")
    timeline = pd.date_range("2025-05-01T00:00:00Z", "2025-05-30T23:45:00Z", freq="15min")
    regular = observed.reindex(timeline)
    missing = regular.value.isna().to_numpy()
    runs = []
    i = 0
    while i < len(timeline):
        if not missing[i]:
            i += 1
            continue
        start = i
        while i < len(timeline) and missing[i]:
            i += 1
        runs.append((start, i))
    assert int(missing.sum()) == 118 and len(runs) == 82
    records, predictions = [], []
    values = regular.value.to_numpy(float)
    revised = values.copy()
    derivation_id = np.full(len(values), "", dtype=object)
    status = np.where(missing, "MISSING_DEFERRED", "ARCHIVED_OBSERVATION").astype(object)
    for k, (start, stop) in enumerate(runs, 1):
        duration = (stop - start) * 15
        rec = {"outage_id": f"POTOMAC-MAY2025-{k:03d}", "series": series,
               "start_utc": timeline[start].isoformat(), "end_utc_exclusive": (timeline[stop - 1] + pd.Timedelta(minutes=15)).isoformat(),
               "missing_samples": stop - start, "missing_duration_minutes": duration,
               "unit": "ft", "reference": "USGS:USGS-01646500:LOCAL_GAGE_ZERO",
               "original_observation_available": False, "empirical_error": None,
               "empirical_coverage": None, "analysis_status": "POSTHOC_NATURAL_OUTAGE_DEMONSTRATION",
               "decision": "DEFER", "reason": "DURATION_OUTSIDE_FROZEN_SUPPORT",
               "method": None, "candidate_halfwidth_ft": None, "normalized_halfwidth": None,
               "legacy_015_station_accept": None, "config_sha256": sha(DATA / "FROZEN_CONFIG.json")}
        if duration in qs.index:
            if start < 4 or stop + 3 >= len(values) or not np.isfinite(values[start - 4:start]).all() or not np.isfinite(values[stop:stop + 4]).all():
                rec["reason"] = "FOUR_OBSERVATIONS_PER_SIDE_UNAVAILABLE"
            else:
                method = methods.loc[duration, "chosen_method"]
                if method != "linear":
                    raise ValueError("Frozen Potomac model is not the expected linear model")
                left, right = float(values[start - 1]), float(values[stop])
                visible_scale = max(0.025 * iqr, 0.05 * iqr + 0.5 * abs(right - left))
                q = float(qs.loc[duration, "q_phase19_conservative"])
                halfwidth = visible_scale * q
                accepted = halfwidth / iqr <= 0.30
                legacy_accepted = visible_scale * float(qs.loc[duration, "q_phase19_station"]) / iqr <= 0.15
                pred = np.linspace(left, right, stop - start + 2)[1:-1]
                rec.update(method=method, candidate_halfwidth_ft=halfwidth, normalized_halfwidth=halfwidth / iqr,
                           calibration_quantile=q, visible_scale_ft=visible_scale, training_iqr_ft=iqr,
                           gate="conservative_quantile_halfwidth_over_training_iqr_le_0.30",
                           decision="ISSUE_ESTIMATE" if accepted else "DEFER", reason="WITHIN_FROZEN_GATE" if accepted else "UNCERTAINTY_GATE_FAILED",
                           legacy_015_station_accept=bool(legacy_accepted),
                           left_record_id=observed.loc[timeline[start - 1], "record_id"],
                           right_record_id=observed.loc[timeline[stop], "record_id"],
                           left_source_sha256=observed.loc[timeline[start - 1], "source_sha256"],
                           right_source_sha256=observed.loc[timeline[stop], "source_sha256"],
                           context_record_ids=regular.iloc[list(range(start - 4, start)) + list(range(stop, stop + 4))].record_id.tolist())
                for idx, value in zip(range(start, stop), pred):
                    predictions.append({"outage_id": rec["outage_id"], "timestamp_utc": timeline[idx].isoformat(),
                                        "candidate_estimate_ft": float(value), "halfwidth_ft": halfwidth,
                                        "issued": bool(accepted), "is_sensor_observation": False,
                                        "ground_truth_ft": None, "absolute_error_ft": None})
                    if accepted:
                        revised[idx] = value
                        derivation_id[idx] = rec["outage_id"]
                        status[idx] = "ESTIMATED_NOT_OBSERVED"
        records.append(rec)
    (out / "outage_provenance.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n" for r in records))
    pd.DataFrame(records).drop(columns=["context_record_ids"], errors="ignore").to_csv(out / "outage_decisions.csv", index=False)
    pd.DataFrame(predictions).to_csv(out / "candidate_estimates.csv", index=False)
    pd.DataFrame({"timestamp_utc": timeline, "archive_value_ft": values, "record_value_ft": revised,
                  "record_status": status, "derivation_id": derivation_id,
                  "source_record_id": regular.record_id.to_numpy()}).to_csv(out / "record_with_explicit_estimate_flags.csv", index=False)
    counts = pd.DataFrame(records).groupby(["missing_duration_minutes", "decision", "reason"]).agg(
        outages=("outage_id", "count"), missing_samples=("missing_samples", "sum")).reset_index()
    counts.to_csv(out / "outage_summary.csv", index=False)
    summary = {"missing_slots": int(missing.sum()), "consecutive_outages": len(runs),
               "attempted_outages": sum(r["method"] is not None for r in records),
               "issued_outages": sum(r["decision"] == "ISSUE_ESTIMATE" for r in records),
               "issued_estimated_slots": int(np.sum(status == "ESTIMATED_NOT_OBSERVED")),
               "deferred_slots": int(np.sum(status == "MISSING_DEFERRED")),
               "accuracy_assessed": False, "coverage_assessed": False,
               "calibration_transfer_validated_for_natural_outages": False,
               "decision_policy": "posthoc_application_of_030_conservative_frozen_gate_with_strict_duration_and_context_support",
               "sources": sources,
               "warning": "Candidates and issued estimates are distinct from archived sensor observations; no physical-truth claim is made."}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "sources"}, indent=2))


if __name__ == "__main__":
    main()
