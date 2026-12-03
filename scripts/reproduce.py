#!/usr/bin/env python3
"""Recompute the archived experiments in an isolated, newly created directory.

This runner never edits frozen data or the repository's archived result tables.
The Phase 20 legacy gate is reproduced exactly, then corrected protocol summaries
and additional analyses are written separately by the revision analysis scripts.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare_csv(reference: Path, actual: Path, keys: list[str], columns: list[str]) -> dict:
    """Match identifiers exactly and numeric summaries to archive precision."""
    a = pd.read_csv(reference, dtype={k: str for k in keys}, float_precision="round_trip").sort_values(keys).reset_index(drop=True)
    b = pd.read_csv(actual, dtype={k: str for k in keys}, float_precision="round_trip").sort_values(keys).reset_index(drop=True)
    if a.duplicated(keys).any() or b.duplicated(keys).any():
        raise AssertionError(f"Duplicate comparison keys: {actual}")
    if len(a) != len(b) or not a[keys].equals(b[keys]):
        raise AssertionError(f"Case identities differ: {actual}")
    largest = 0.0
    for col in columns:
        if pd.api.types.is_numeric_dtype(a[col]) and pd.api.types.is_numeric_dtype(b[col]):
            av, bv = a[col].to_numpy(float), b[col].to_numpy(float)
            if not np.allclose(av, bv, rtol=2e-9, atol=1e-10, equal_nan=True):
                raise AssertionError(f"Numerical mismatch: {actual.name}:{col}")
            if np.isfinite(av - bv).any():
                largest = max(largest, float(np.nanmax(np.abs(av - bv))))
        elif not a[col].fillna("").astype(str).equals(b[col].fillna("").astype(str)):
            raise AssertionError(f"Categorical mismatch: {actual.name}:{col}")
    return {"reference": str(reference.relative_to(ROOT)), "generated": str(actual),
            "rows": len(a), "compared_columns": columns, "maximum_absolute_numeric_difference": largest,
            "status": "MATCH"}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=ROOT / "runs" / "reproduction",
                   help="New/empty directory for regenerated data, logs and validation report")
    p.add_argument("--phase22-source-dir", type=Path,
                   help="Optional authorized directory holding the three original Phase22 source ZIPs")
    args = p.parse_args()
    out = args.output.resolve()
    if out == ROOT or ROOT.is_relative_to(out):
        raise SystemExit("Output must not be the repository or its parent.")
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"Output is not empty; choose a new directory: {out}")
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    logs = out / "logs"
    logs.mkdir()
    for folder in ("analysis", "inputs", "experiments", "phase22", "figures", "historical", "additional_data"):
        shutil.copytree(ROOT / folder, work / folder,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for folder in (work / "analysis" / "verified_results", work / "analysis" / "crossed_results",
                   work / "analysis" / "bootstrap_recheck" / "results",
                   work / "experiments" / "provenance_ablation" / "results",
                   work / "experiments" / "shifted_start" / "shifted_replay" / "verified_results",
                   work / "experiments" / "shifted_start" / "results", work / "phase22" / "results"):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    report = {"status": "RUNNING", "started_utc": pd.Timestamp.now(tz="UTC").isoformat(),
              "python": sys.version, "platform": platform.platform(),
              "analysis_status": "REPLAY_OF_ARCHIVED_EXPERIMENTS_AND_ADDITIONAL_PERIOD",
              "legacy_gate": "station quantiles; normalized halfwidth <= 0.15",
              "phase22_mode": "RELEASED_STRUCTURED_SNAPSHOTS", "steps": [], "comparisons": []}
    report["packages"] = {}
    for name in ("numpy", "pandas", "scipy", "matplotlib", "rdflib", "jsonschema", "PyMuPDF", "openpyxl"):
        try:
            report["packages"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            report["packages"][name] = "NOT_INSTALLED"
    def save() -> None:
        (out / "validation_report.json").write_text(json.dumps(report, indent=2) + "\n")
    def run(relative: str, *extra: str, label_suffix: str = "") -> None:
        script = work / relative
        label = relative.replace("/", "__").replace(".py", "") + ("__" + label_suffix if label_suffix else "")
        start = time.monotonic()
        print(f"Running {relative}", flush=True)
        with (logs / (label + ".log")).open("w", encoding="utf8") as log:
            result = subprocess.run([sys.executable, str(script), *extra], cwd=work,
                                    stdout=log, stderr=subprocess.STDOUT,
                                    env={**os.environ, "MPLBACKEND": "Agg", "PYTHONHASHSEED": "0"})
        report["steps"].append({"script": relative, "script_sha256": sha(script),
                                "arguments": [str(x).replace(str(work), "work").replace(str(out), ".") for x in extra],
                                "elapsed_seconds": round(time.monotonic() - start, 3),
                                "exit_code": result.returncode, "log": f"logs/{label}.log"})
        save()
        if result.returncode:
            raise RuntimeError(f"Stage failed: {relative}; inspect {logs / (label + '.log')}")
    def copy(src: Path, dest: Path) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    def check(ref: str, got: str, keys: list[str], columns: list[str]) -> None:
        comparison = compare_csv(ROOT / ref, work / got, keys, columns)
        comparison["generated"] = "work/" + got
        report["comparisons"].append(comparison)
    try:
        run("analysis/run_primary_replay.py")
        for name in ("phase20_all_methods.csv", "phase20_frozen_adaptive.csv"):
            copy(work / "analysis/verified_results" / name, work / "inputs" / name)
        check("inputs/phase20_all_methods.csv", "analysis/verified_results/phase20_all_methods.csv",
              ["case_id", "method"], ["normalized_mae", "max_abs_error", "halfwidth", "accepted_primary_gate", "covered_whole_gap"])
        run("analysis/replay_method_calibration.py")
        copy(work / "analysis/verified_results/phase21_exploratory_replay_per_case.csv",
             work / "inputs/phase21_exploratory_replay_per_case.csv")
        check("inputs/phase21_exploratory_replay_per_case.csv", "analysis/verified_results/phase21_exploratory_replay_per_case.csv",
              ["case_id", "method"], ["normalized_mae", "max_abs_error", "interval_halfwidth", "whole_gap_covered", "accepted"])
        for name in ("phase20_frozen_adaptive.csv", "phase21_exploratory_replay_per_case.csv"):
            copy(work / "inputs" / name, work / "analysis/bootstrap_recheck/inputs" / name)
        run("analysis/bootstrap_recheck/run_step1e_bootstrap.py")
        for name in ("bootstrap_summary.csv", "calendar_block_sensitivity_summary.csv", "paired_case_metrics.csv"):
            copy(work / "analysis/bootstrap_recheck/results" / name, work / "inputs" / name)
        run("analysis/run_crossed_start_exploratory.py")
        check("analysis/crossed_results/phase20_frozen_adaptive.csv", "analysis/crossed_results/phase20_frozen_adaptive.csv",
              ["case_id"], ["normalized_mae", "halfwidth", "accepted_primary_gate", "covered_whole_gap"])
        copy(work / "inputs/phase20_frozen_adaptive.csv", work / "experiments/shifted_start/inputs/phase20_frozen_adaptive.csv")
        run("experiments/shifted_start/shifted_replay/run_shifted.py")
        run("experiments/shifted_start/check_shifted_comparison.py")
        copy(work / "experiments/shifted_start/results/shifted_comparison_summary.csv", work / "inputs/shifted_comparison_summary.csv")
        copy(work / "inputs/phase20_frozen_adaptive.csv", work / "experiments/provenance_ablation/inputs/phase20_frozen_adaptive.csv")
        run("experiments/provenance_ablation/run_phase20_provenance_ablation.py")
        run("experiments/provenance_ablation/test_ablation_guards.py")
        if args.phase22_source_dir:
            source_dir = args.phase22_source_dir.resolve()
            private = work / "phase22/original_archives"
            private.mkdir(exist_ok=True)
            for name in ("01491000-request(1).zip", "01646500-request(1).zip", "P4_20_results_to_upload(1).zip"):
                if not (source_dir / name).is_file():
                    raise FileNotFoundError(f"Required authorized source missing: {source_dir / name}")
                copy(source_dir / name, private / name)
            report["phase22_mode"] = "AUTHORIZED_ORIGINAL_DOCUMENT_VERIFICATION"
            run("phase22/code/01_prepare_evidence.py", str(source_dir))
        if not args.phase22_source_dir:
            public_manifest = json.loads((work / "phase22/inputs/public_snapshot_manifest.json").read_text())
            if sha(work / "phase22/inputs/evaluation_input_snapshots.json") != public_manifest["released_snapshot_sha256"]:
                raise ValueError("Released Phase22 snapshot hash mismatch")
        run("phase22/code/02_execute_gates.py")
        run("phase22/code/03_score_and_report.py")
        check("inputs/phase22_case_level_decisions.csv", "phase22/results/case_level_decisions.csv",
              ["task_id", "gate"], ["decision", "reason_codes", "used_source_ids"])
        for name in ("case_level_decisions.csv", "comparison_by_cohort.csv"):
            copy(work / "phase22/results" / name, work / "inputs" / ("phase22_" + name))
        run("analysis/run_final_audit.py")
        run("analysis/make_extra_figures.py")
        run("analysis/run_natural_outage_demo.py", "--output", str(out / "natural_outages"))
        run("analysis/run_historical_audit.py", "--repo", str(work),
            "--output", str(work / "results/historical_audit"))
        run("analysis/run_statistical_revision.py", "--repo-root", str(work),
            "--output", str(work / "results/revision"))
        run("analysis/run_noaa_residual_baseline.py", "--repo", str(work),
            "--output", str(work / "results/noaa_residual"))
        check("results/historical_audit/phase18_method_selection_verification.csv",
              "results/historical_audit/phase18_method_selection_verification.csv",
              ["series", "gap_minutes"], ["chosen_method_replayed", "chosen_method_frozen", "same_method"])
        check("results/revision/method_summary.csv", "results/revision/method_summary.csv", ["method"],
              ["n", "mean_nmae_equal_gap", "mean_nmae_equal_station", "median_nmae_equal_gap", "p90_nmae_equal_gap", "wins_vs_pchip", "ties_vs_pchip"])
        check("results/revision/gate_summary.csv", "results/revision/gate_summary.csv",
              ["gate", "scope", "station", "gap_minutes"], ["n", "covered", "accepted", "accepted_covered", "accepted_primary_exceedances"])
        check("results/noaa_residual/noaa_residual_summary.csv", "results/noaa_residual/noaa_residual_summary.csv",
              ["method"], ["n", "mean_nmae_equal_station", "mean_nmae_equal_gap", "median_nmae", "p90_nmae"])
        # Evaluate the released additional-period archives only. Never call the
        # acquisition, initial-freeze, or cadence-amendment commands in a replay.
        for mode in ("aligned", "strict"):
            folder = f"results/additional_period_{mode}"
            run("analysis/run_additional_period_cadence.py", "evaluate", "--mode", mode,
                "--repo", str(work), "--output", str(work / folder), label_suffix=mode)
            check(folder + "/case_scores.csv", folder + "/case_scores.csv", ["case_id", "policy"],
                  ["series", "provider", "station", "timestamp_start", "month", "gap_minutes", "gap_samples", "method",
                   "mae", "rmse", "max_abs_error", "nmae", "nrmse", "iqr_training", "visible_scale", "q_conservative",
                   "halfwidth", "normalized_halfwidth", "covered", "accepted", "over_primary", "over_secondary",
                   "unit", "reference", "left_record_id", "right_record_id", "left_source_sha", "right_source_sha"])
            check(folder + "/excluded_windows.csv", folder + "/excluded_windows.csv", ["case_id"],
                  ["reason", "unavailable_required_slots", "first_unavailable"])
            check(folder + "/method_gate_summary.csv", folder + "/method_gate_summary.csv", ["policy", "scope"],
                  ["n", "n_stations_with_cases", "nmae_equal_gap", "nmae_equal_station", "covered", "accepted", "accepted_covered",
                   "accepted_primary_exceedances", "accepted_secondary_exceedances"])
        run("analysis/verify_additional_period.py", "--repo", str(work), "--results", str(work / "results"))
        report["status"] = "PASS"
        report["limitations"] = [
            "Original Phase21 execution source was not recovered; the included method-calibration replay is an independent reconstruction.",
            "Phase22 source-free mode reproduces decisions from released researcher-interpreted facts; it does not re-extract or independently adjudicate restricted source documents.",
            "Phase22 RDF checks are local structural/policy checks, not a complete SHACL processor.",
            "Timing measurements vary by environment and are not compared byte-for-byte.",
            "Legacy Phase20 outputs retain the archived 0.15 station gate; corrected 0.30 conservative and station-weighted summaries are separate revision analyses.",
            "The additional-period aligned-cadence rule was amended after source-quality inspection and before scoring; the strict-cadence analysis is retained as a sensitivity. Replay does not constitute a new blinded evaluation."]
    except Exception as exc:
        report["status"] = "FAIL"
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        report["finished_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
        save()
    print(f"PASS: regenerated archived experiments; validation report: {out / 'validation_report.json'}")


if __name__ == "__main__":
    main()
