#!/usr/bin/env python3
"""Reconcile the Paper 4 gate definitions and add descriptive paired summaries.

This script reads preserved case-level scores, not newly collected observations.
No model, multiplier, gate, or reference IQR is fitted or overwritten. All new
outputs are retrospective audits/sensitivities. The old filenames containing
"primary" are treated as historical labels: they encode the station q / 0.15
legacy diagnostic, not the conservative q / 0.30 MAIN protocol risk screen.

Usage:
  python run_statistical_revision.py --repo-root PATH --output PATH

Dependencies: Python >=3.10, numpy, pandas, matplotlib. No network access is used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd

METHODS = ["persistence", "linear", "pchip", "harmonic", "adaptive", "localtrend"]
TIE_TOL = 1e-12
SEED = 20261109
REPS = 2000
GATE_LEGACY = "station_q_threshold_0.15_legacy"
GATE_MAIN = "conservative_q_threshold_0.30_MAIN"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ratio(n: float, d: float) -> float:
    return float(n / d) if d else float("nan")


def load_inputs(root: Path):
    inputs = {
        "adaptive": root / "analysis/verified_results/phase20_frozen_adaptive.csv",
        "baselines": root / "analysis/verified_results/phase20_all_methods.csv",
        "localtrend": root / "inputs/phase21_exploratory_replay_per_case.csv",
        "quantiles": root / "analysis/phase20_output/frozen_inputs/phase19_interval_quantiles.csv",
        "profiles": root / "analysis/phase20_output/frozen_inputs/phase18_series_profiles.csv",
        "protocol": root / "analysis/phase20_output/PROTOCOL_FROZEN.md",
        "config": root / "analysis/phase20_output/FROZEN_CONFIG.json",
    }
    for key, path in inputs.items():
        if not path.is_file():
            raise FileNotFoundError(f"Required {key} input not found: {path}")
    a = pd.read_csv(inputs["adaptive"])
    b = pd.read_csv(inputs["baselines"])
    e = pd.read_csv(inputs["localtrend"])
    q = pd.read_csv(inputs["quantiles"])
    p = pd.read_csv(inputs["profiles"])
    config = json.loads(inputs["config"].read_text())
    assert len(a) == 576 and a.case_id.is_unique
    assert len(b) == 2304 and not b.duplicated(["case_id", "method"]).any()
    assert set(b.method) == set(METHODS[:4])
    assert len(e) == 1152 and not e.duplicated(["case_id", "method"]).any()
    assert set(e.method) == {"pchip", "localtrend"}
    assert a.station.nunique() == 5 and set(a.gap_minutes) == {30, 60, 180, 360}
    assert not a[["mae", "normalized_mae", "iqr_training", "visible_scale", "max_abs_error"]].isna().any().any()
    assert (a.iqr_training > 0).all()
    assert np.allclose(a.mae / a.iqr_training, a.normalized_mae, rtol=1e-10, atol=1e-11)
    profile_check = a[["series", "iqr_training"]].drop_duplicates().merge(
        p[["series", "training_iqr"]], on="series", validate="one_to_one"
    )
    assert len(profile_check) == 5
    assert np.allclose(profile_check.iqr_training, profile_check.training_iqr, atol=1e-14, rtol=1e-12)
    a = a.merge(q, on=["series", "gap_minutes"], validate="many_to_one")
    assert len(a) == 576 and not a.q_phase19_conservative.isna().any()
    assert np.allclose(a.q_phase19_station, a.calibration_quantile, rtol=1e-10, atol=1e-10)
    a["primary_tolerance"] = np.where(a.provider.eq("NOAA"), .05, .10)
    a["secondary_tolerance"] = 2 * a.primary_tolerance
    a["over_primary"] = a.max_abs_error > a.primary_tolerance
    a["over_secondary"] = a.max_abs_error > a.secondary_tolerance
    a["day"] = pd.to_datetime(a.timestamp_start, utc=True).dt.day
    a["block5"] = (a.day - 1) // 5
    assert a.block5.nunique() == 6
    # Pair methods on immutable case IDs; never assume CSV row ordering matches.
    wide = a[["case_id", "series", "station", "provider", "unit", "gap_minutes", "day", "block5", "iqr_training"]].copy()
    scores = b.pivot(index="case_id", columns="method", values="normalized_mae")
    wide = wide.merge(scores, on="case_id", validate="one_to_one")
    wide["adaptive"] = a.set_index("case_id").loc[wide.case_id, "normalized_mae"].to_numpy()
    lt = e.loc[e.method.eq("localtrend"), ["case_id", "normalized_mae"]].rename(columns={"normalized_mae": "localtrend"})
    wide = wide.merge(lt, on="case_id", validate="one_to_one")
    ep = e.loc[e.method.eq("pchip")].set_index("case_id")
    assert np.allclose(wide.pchip, ep.loc[wide.case_id, "normalized_mae"], atol=1e-10, rtol=1e-10)
    assert not wide[METHODS].isna().any().any()
    long = b.copy()
    aa = a[b.columns].copy()
    aa["method"] = "adaptive"
    ll = a[b.columns].copy()
    ll["method"] = "localtrend"
    lt_scores = e.loc[e.method.eq("localtrend")].set_index("case_id")
    ll["normalized_mae"] = lt_scores.loc[ll.case_id, "normalized_mae"].to_numpy()
    ll["mae"] = ll.normalized_mae * ll.iqr_training
    ll["max_abs_error"] = lt_scores.loc[ll.case_id, "max_abs_error"].to_numpy()
    # The released local-trend case file does not contain RMSE. Do not invent it.
    ll["rmse"] = np.nan
    long = pd.concat([long, aa, ll], ignore_index=True)
    return inputs, a, b, e, q, p, config, profile_check, wide, long


def descriptive_methods(wide: pd.DataFrame, long: pd.DataFrame, out: Path):
    summaries = []
    for name in METHODS:
        values = wide[name].to_numpy()
        diff = values - wide.pchip.to_numpy()
        summaries.append({
            "method": name, "n": len(values), "mean_nmae_equal_gap": values.mean(),
            "mean_nmae_equal_station": wide.groupby("station")[name].mean().mean(),
            "median_nmae_equal_gap": np.quantile(values, .5),
            "p90_nmae_equal_gap": np.quantile(values, .9),
            "wins_vs_pchip": int((diff < -TIE_TOL).sum()),
            "ties_vs_pchip": int((np.abs(diff) <= TIE_TOL).sum()),
            "losses_vs_pchip": int((diff > TIE_TOL).sum()),
            "win_fraction_vs_pchip_equal_gap": (diff < -TIE_TOL).mean(),
            "tie_fraction_vs_pchip_equal_gap": (np.abs(diff) <= TIE_TOL).mean(),
            "tie_tolerance_nmae": TIE_TOL,
            "status": "posthoc_comparator" if name == "localtrend" else "frozen_method",
        })
    method_summary = pd.DataFrame(summaries)
    method_summary.to_csv(out / "method_summary.csv", index=False)
    # Only station-specific physical units are meaningful: no NOAA/USGS pooling.
    absolute = []
    for (station, method), g in long.groupby(["station", "method"], sort=True):
        assert g.unit.nunique() == 1 and g.iqr_training.nunique() == 1
        absolute.append({
            "station": station, "method": method, "n": len(g), "unit": g.unit.iloc[0],
            "iqr_training": g.iqr_training.iloc[0], "mean_mae": g.mae.mean(),
            "median_mae": g.mae.median(), "p90_mae": g.mae.quantile(.9),
            "mean_nmae": g.normalized_mae.mean(),
            "mean_per_gap_rmse": g.rmse.mean(),
            "rmse_available_cases": int(g.rmse.notna().sum()),
            "mean_max_abs_error": g.max_abs_error.mean(), "p90_max_abs_error": g.max_abs_error.quantile(.9),
            "mae_origin": "nmae_times_frozen_iqr" if method == "localtrend" else "preserved_case_score",
        })
    pd.DataFrame(absolute).to_csv(out / "station_errors_original_units.csv", index=False)
    physical_strata = []
    for (station, gap, method), g in long.groupby(["station", "gap_minutes", "method"], sort=True):
        physical_strata.append({
            "station": station, "gap_minutes": gap, "method": method, "n": len(g),
            "unit": g.unit.iloc[0], "iqr_training": g.iqr_training.iloc[0],
            "mean_mae": g.mae.mean(), "mean_per_gap_rmse": g.rmse.mean(),
            "mean_max_abs_error": g.max_abs_error.mean(), "largest_max_abs_error": g.max_abs_error.max(),
            "mean_nmae": g.normalized_mae.mean(), "mean_per_gap_nrmse": (g.rmse / g.iqr_training).mean(),
            "rmse_available_cases": int(g.rmse.notna().sum()),
            "aggregation": "equal_gap_within_station_duration",
        })
    pd.DataFrame(physical_strata).to_csv(out / "station_duration_errors_original_units.csv", index=False)
    nrmse_rows = []
    long["normalized_rmse"] = long.rmse / long.iqr_training
    for method, g in long.groupby("method", sort=True):
        nrmse_rows.append({"method": method, "n": len(g), "rmse_available_cases": int(g.rmse.notna().sum()),
            "mean_per_gap_nrmse_equal_gap": g.normalized_rmse.mean(),
            "mean_per_gap_nrmse_equal_station": g.groupby("station").normalized_rmse.mean().mean(),
            "note": "not_archived" if method == "localtrend" else "preserved_per_gap_rmse_divided_by_frozen_station_iqr"})
    pd.DataFrame(nrmse_rows).to_csv(out / "nrmse_supplementary.csv", index=False)
    strata = []
    for scope, keys in [("station", ["station"]), ("duration", ["gap_minutes"]), ("station_duration", ["station", "gap_minutes"])]:
        for key, g in wide.groupby(keys, sort=True):
            if not isinstance(key, tuple):
                key = (key,)
            identity = dict(zip(keys, key))
            for name in METHODS:
                diff = g[name] - g.pchip
                strata.append({"scope": scope, **identity, "method": name, "n": len(g),
                    "mean_nmae_equal_gap": g[name].mean(),
                    "mean_nmae_equal_station": g.groupby("station")[name].mean().mean(),
                    "median_nmae": g[name].median(), "p90_nmae": g[name].quantile(.9),
                    "wins_vs_pchip": int((diff < -TIE_TOL).sum()),
                    "ties_vs_pchip": int((diff.abs() <= TIE_TOL).sum()),
                    "losses_vs_pchip": int((diff > TIE_TOL).sum())})
    pd.DataFrame(strata).to_csv(out / "method_strata.csv", index=False)
    contributions = []
    total_delta = (wide.pchip - wide.adaptive).mean()
    for gap, g in wide.groupby("gap_minutes"):
        delta = (g.pchip - g.adaptive).mean()
        contribution = len(g) / len(wide) * delta
        contributions.append({"gap_minutes": gap, "n": len(g), "adaptive_nmae": g.adaptive.mean(),
            "pchip_nmae": g.pchip.mean(), "pchip_minus_adaptive": delta,
            "weighted_contribution_to_pooled_difference": contribution,
            "share_of_net_pooled_difference": contribution / total_delta})
    pd.DataFrame(contributions).to_csv(out / "duration_improvement_decomposition.csv", index=False)
    return method_summary


def figures(methods: pd.DataFrame, gates: pd.DataFrame, out: Path):
    """Plot protocol-aligned numerical summaries; output PNG and vector PDF."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figdir = out / "figures"
    figdir.mkdir(exist_ok=True)
    names = {"persistence": "Persistence", "linear": "Linear", "pchip": "PCHIP", "harmonic": "Harmonic", "adaptive": "Frozen selector", "localtrend": "Local trend*"}
    plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False, "savefig.facecolor": "white"})
    def finish(fig, name):
        fig.tight_layout()
        for suffix in ["png", "pdf"]:
            fig.savefig(figdir / f"{name}.{suffix}", dpi=220, bbox_inches="tight")
        plt.close(fig)
    m = methods.set_index("method").loc[METHODS]
    fig, ax = plt.subplots(figsize=(7.0, 4.1))
    colors = ["#778694"] * 4 + ["#176b8e", "#bd7129"]
    bars = ax.bar([names[x] for x in METHODS], m.mean_nmae_equal_station, color=colors, width=.65)
    for bar, val in zip(bars, m.mean_nmae_equal_station):
        ax.text(bar.get_x()+bar.get_width()/2, val+.006, f"{val:.4f}", ha="center", fontsize=9)
    ax.set_ylim(0, .315)
    ax.set_ylabel("Mean NMAE (equal station weighting)")
    ax.tick_params(axis="x", labelsize=9)
    ax.set_title("May 2025 artificial-gap reconstruction")
    fig.text(.5, -.01, "*Local-trend smoother added after the frozen evaluation design.", ha="center", fontsize=9)
    finish(fig, "F1_method_errors_protocol_aligned")
    main = gates[gates.gate.eq(GATE_MAIN)]
    d = main[main.scope.eq("duration")].sort_values("gap_minutes")
    fig, ax = plt.subplots(figsize=(6.4, 3.9))
    bars = ax.bar([str(int(x)) for x in d.gap_minutes], 100*d.acceptance_equal_station, color="#176b8e", width=.58)
    for bar, row in zip(bars, d.itertuples()):
        ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+2, f"{int(row.accepted)}/{int(row.n)}", ha="center", fontsize=10)
    ax.set_ylim(0,100)
    ax.set_xlabel("Artificial-gap duration (min)")
    ax.set_ylabel("Accepted fraction (%)\n(equal station weighting)")
    ax.set_title("Frozen MAIN conservative gate (threshold 0.30)")
    fig.text(.5, -.01, "Labels show accepted/eligible gap counts; bars average the five station fractions.", ha="center", fontsize=8.5)
    finish(fig, "F2_acceptance_by_duration_protocol_aligned")
    s = main[main.scope.eq("station")].set_index("station").loc[["8518750","8724580","9414290","USGS-01491000","USGS-01646500"]]
    labels = ["Battery\n8518750", "Key West\n8724580", "San Francisco\n9414290", "Choptank\n01491000", "Potomac\n01646500"]
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    bars = ax.bar(labels, 100*s.acceptance_equal_gap, color=["#176b8e"]*3+["#bd7129"]*2, width=.62)
    for bar, row in zip(bars, s.itertuples()):
        ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+2, f"{int(row.accepted)}/{int(row.n)}", ha="center", fontsize=10)
    ax.set_ylim(0,100)
    ax.set_ylabel("Accepted fraction (%)")
    ax.set_title("Station output under the frozen MAIN conservative gate")
    fig.text(.5, -.01, "Labels show accepted/eligible gaps. Nonzero output does not imply conditional coverage.", ha="center", fontsize=8.5)
    finish(fig, "F3_station_acceptance_protocol_aligned")


def crossed_start_summary(root: Path, out: Path):
    """Apply the frozen MAIN definition to the existing posthoc crossed masks."""
    src = root / "analysis/crossed_results/phase20_frozen_adaptive.csv"
    if not src.is_file():
        return
    a = pd.read_csv(src)
    b = pd.read_csv(root / "analysis/crossed_results/phase20_all_methods.csv")
    q = pd.read_csv(root / "analysis/phase20_output/frozen_inputs/phase19_interval_quantiles.csv")
    assert len(a) == 2294 and a.case_id.is_unique
    assert len(b) == 4*len(a)
    g = a.merge(q[["series", "gap_minutes", "q_phase19_conservative"]], on=["series", "gap_minutes"], validate="many_to_one")
    g["MAIN_halfwidth"] = g.visible_scale*g.q_phase19_conservative
    g["MAIN_accepted"] = g.MAIN_halfwidth/g.iqr_training <= .30
    g["MAIN_covered"] = g.max_abs_error <= g.MAIN_halfwidth + TIE_TOL
    g["over_primary"] = g.max_abs_error > np.where(g.provider.eq("NOAA"), .05, .10)
    g["over_secondary"] = g.max_abs_error > np.where(g.provider.eq("NOAA"), .10, .20)
    g["start_hour_utc"] = pd.to_datetime(g.timestamp_start, utc=True).dt.hour
    g.to_csv(out / "crossed_start_MAIN_cases.csv", index=False)
    rows = []
    for method in METHODS[:4] + ["adaptive"]:
        z = a if method == "adaptive" else b[b.method.eq(method)]
        rows.append({"method": method, "n": len(z), "mean_nmae_equal_gap": z.normalized_mae.mean(),
            "mean_nmae_equal_station": z.groupby("station").normalized_mae.mean().mean(),
            "interpretation": "posthoc_crossed_masks_same_May_observations"})
    pd.DataFrame(rows).to_csv(out / "crossed_start_method_summary.csv", index=False)
    rows = []
    for scope, keys in [("overall", []), ("duration", ["gap_minutes"]), ("station", ["station"]), ("start_duration", ["start_hour_utc", "gap_minutes"])]:
        groups = [((), g)] if not keys else list(g.groupby(keys, sort=True))
        for key, z in groups:
            if not isinstance(key, tuple): key = (key,)
            accepted = z[z.MAIN_accepted]
            rows.append({"scope": scope, **dict(zip(keys, key)), "n": len(z),
                "accepted": len(accepted), "acceptance_equal_gap": len(accepted)/len(z),
                "acceptance_equal_station": z.groupby("station").MAIN_accepted.mean().mean(),
                "covered": int(z.MAIN_covered.sum()), "coverage_equal_gap": z.MAIN_covered.mean(),
                "coverage_equal_station": z.groupby("station").MAIN_covered.mean().mean(),
                "accepted_covered": int(accepted.MAIN_covered.sum()),
                "accepted_coverage": ratio(accepted.MAIN_covered.sum(), len(accepted)),
                "accepted_primary_exceedances": int(accepted.over_primary.sum()),
                "accepted_secondary_exceedances": int(accepted.over_secondary.sum())})
    pd.DataFrame(rows).to_csv(out / "crossed_start_MAIN_gate_summary.csv", index=False)


def gate_summaries(a: pd.DataFrame, out: Path):
    gate_frames = []
    for qname in ["phase18_legacy", "phase19_pooled", "phase19_station", "phase19_conservative"]:
        for threshold in [.15, .30]:
            label = f"{qname}_threshold_{threshold:.2f}"
            if qname == "phase19_station" and threshold == .15:
                label = GATE_LEGACY
            if qname == "phase19_conservative" and threshold == .30:
                label = GATE_MAIN
            g = a[["case_id", "station", "provider", "unit", "gap_minutes", "iqr_training", "normalized_mae", "max_abs_error", "over_primary", "over_secondary", "visible_scale"]].copy()
            g["gate"] = label
            g["quantile_variant"] = qname
            g["threshold"] = threshold
            g["quantile"] = a[f"q_{qname}"].to_numpy()
            g["halfwidth"] = g.visible_scale * g["quantile"]
            g["normalized_halfwidth"] = g.halfwidth / g.iqr_training
            g["covered"] = g.max_abs_error <= g.halfwidth + TIE_TOL
            g["accepted"] = g.normalized_halfwidth <= threshold
            gate_frames.append(g)
    cases = pd.concat(gate_frames, ignore_index=True)
    cases.to_csv(out / "gate_case_decisions.csv", index=False)
    rows = []
    for label, group in cases.groupby("gate", sort=False):
        groups = [("overall", {}, group)]
        for scope, keys in [("station", ["station"]), ("duration", ["gap_minutes"]), ("station_duration", ["station", "gap_minutes"])]:
            for key, g in group.groupby(keys, sort=True):
                if not isinstance(key, tuple): key = (key,)
                groups.append((scope, dict(zip(keys, key)), g))
        for scope, identity, g in groups:
            acc = g[g.accepted]
            rej = g[~g.accepted]
            # Accepted conditional equal-station rates omit zero-accept stations.
            # The explicit denominator avoids interpreting this as full support.
            rows.append({"gate": label, "scope": scope, **identity, "n": len(g),
                "covered": int(g.covered.sum()), "coverage_equal_gap": g.covered.mean(),
                "coverage_equal_station": g.groupby("station").covered.mean().mean(),
                "accepted": len(acc), "acceptance_equal_gap": len(acc) / len(g),
                "acceptance_equal_station": g.groupby("station").accepted.mean().mean(),
                "accepted_covered": int(acc.covered.sum()), "accepted_coverage_equal_gap": ratio(acc.covered.sum(), len(acc)),
                "accepted_coverage_equal_station": acc.groupby("station").covered.mean().mean(),
                "stations_with_accepted_cases": acc.station.nunique(),
                "rejected": len(rej), "rejected_covered": int(rej.covered.sum()),
                "rejected_coverage_equal_gap": ratio(rej.covered.sum(), len(rej)),
                "accepted_primary_exceedances": int(acc.over_primary.sum()),
                "accepted_primary_exceedance_fraction": ratio(acc.over_primary.sum(), len(acc)),
                "accepted_secondary_exceedances": int(acc.over_secondary.sum()),
                "accepted_secondary_exceedance_fraction": ratio(acc.over_secondary.sum(), len(acc)),
                "accepted_mean_nmae": acc.normalized_mae.mean(), "rejected_mean_nmae": rej.normalized_mae.mean(),
                "mean_normalized_halfwidth": g.normalized_halfwidth.mean()})
    summary = pd.DataFrame(rows)
    summary.to_csv(out / "gate_summary_all_strata.csv", index=False)
    summary[summary.scope.eq("overall")].to_csv(out / "gate_summary.csv", index=False)
    # A halfwidth-allowance floor changes only the acceptance allowance, not
    # the uncertainty scale v or quantile q, and is not instrument accuracy.
    ch = cases[cases.gate.eq(GATE_LEGACY) & cases.station.eq("USGS-01491000")]
    floor_rows = []
    for floor in [0, .006, .010, .012, .015, .020, .025, .030, .050, .075, .100]:
        allowed = np.maximum(.15 * ch.iqr_training, floor)
        accept = ch.halfwidth <= allowed + TIE_TOL
        z = ch[accept]
        floor_rows.append({"allowable_halfwidth_floor_ft": floor,
            "frozen_iqr_ft": .04, "original_normalized_allowance": .15,
            "actual_allowable_halfwidth_ft": float(allowed.iloc[0]) if isinstance(allowed, pd.Series) else float(allowed[0]),
            "n": len(ch), "accepted": len(z), "acceptance": len(z) / len(ch),
            "accepted_covered": int(z.covered.sum()), "accepted_coverage": ratio(z.covered.sum(), len(z)),
            "accepted_primary_exceedances": int(z.over_primary.sum()),
            "accepted_primary_exceedance_fraction": ratio(z.over_primary.sum(), len(z)),
            "accepted_mae_ft": (z.normalized_mae * z.iqr_training).mean(),
            "interpretation": "posthoc_allowance_sensitivity_frozen_intervals_not_recalibrated"})
    pd.DataFrame(floor_rows).to_csv(out / "choptank_allowance_floor_sensitivity.csv", index=False)
    lower_bounds = []
    for gap, g in ch.groupby("gap_minutes"):
        assert g["quantile"].nunique() == 1
        q = g["quantile"].iloc[0]
        iqr = g.iqr_training.iloc[0]
        lower_bounds.append({"gap_minutes": gap, "station_quantile": q,
            "min_visible_scale_ft": .05 * iqr, "min_halfwidth_ft": q * .05 * iqr,
            "original_allowed_halfwidth_ft": .15 * iqr,
            "zero_acceptance_structurally_inevitable": bool(q * .05 > .15)})
    pd.DataFrame(lower_bounds).to_csv(out / "choptank_gate_lower_bounds.csv", index=False)
    legacy = cases[cases.gate.eq(GATE_LEGACY)].set_index("case_id")
    original = a.set_index("case_id")
    assert (legacy.loc[original.index, "accepted"].to_numpy() == original.accepted_primary_gate.to_numpy()).all()
    assert (legacy.loc[original.index, "covered"].to_numpy() == original.covered_whole_gap.to_numpy()).all()
    main = cases[cases.gate.eq(GATE_MAIN)].set_index("case_id")
    return cases, summary, legacy, main


def bootstrap(wide: pd.DataFrame, legacy: pd.DataFrame, main: pd.DataFrame, out: Path, reps: int):
    w = wide.copy()
    for prefix, gate in [("legacy", legacy), ("MAIN", main)]:
        for field in ["covered", "accepted"]:
            w[f"{prefix}_{field}"] = gate.loc[w.case_id, field].to_numpy(dtype=float)
    # Six nonoverlapping five-day UTC blocks; this is the existing analysis's
    # block definition, not an independent sample from a station population.
    mean_fields = METHODS + ["legacy_covered", "legacy_accepted", "MAIN_covered", "MAIN_accepted"]
    x = w[mean_fields].to_numpy(dtype=float)
    groups = {station: [np.flatnonzero(w.station.eq(station) & w.block5.eq(k)) for k in range(6)] for station in sorted(w.station.unique())}
    cal = [np.flatnonzero(w.block5.eq(k)) for k in range(6)]
    station_rng = np.random.default_rng(SEED)
    calendar_rng = np.random.default_rng(SEED)
    station_reps, calendar_reps = [], []
    for r in range(reps):
        station_means = []
        for station, blocks in groups.items():
            ix = np.concatenate([blocks[k] for k in station_rng.integers(0, 6, size=6)])
            station_means.append(x[ix].mean(axis=0))
        m = np.mean(station_means, axis=0)
        s = {"replicate": r, **{field: m[i] for i, field in enumerate(mean_fields)}}
        s["adaptive_minus_pchip"] = s["adaptive"] - s["pchip"]
        s["adaptive_minus_localtrend"] = s["adaptive"] - s["localtrend"]
        station_reps.append(s)
        ix = np.concatenate([cal[k] for k in calendar_rng.integers(0, 6, size=6)])
        z = x[ix]
        c = {"replicate": r, **{field: z[:, i].mean() for i, field in enumerate(mean_fields)}}
        c["adaptive_minus_pchip"] = c["adaptive"] - c["pchip"]
        c["adaptive_minus_localtrend"] = c["adaptive"] - c["localtrend"]
        pchip = z[:, METHODS.index("pchip")]
        for i, method in enumerate(METHODS):
            c[f"{method}_median"] = np.quantile(z[:, i], .5)
            c[f"{method}_p90"] = np.quantile(z[:, i], .9)
            c[f"{method}_win_fraction_vs_pchip"] = (z[:, i] - pchip < -TIE_TOL).mean()
            c[f"{method}_tie_fraction_vs_pchip"] = (np.abs(z[:, i] - pchip) <= TIE_TOL).mean()
        calendar_reps.append(c)
    sr, cr = pd.DataFrame(station_reps), pd.DataFrame(calendar_reps)
    sr.to_csv(out / "station_block_bootstrap_replicates.csv", index=False)
    cr.to_csv(out / "calendar_block_bootstrap_replicates.csv", index=False)
    sobs = w.groupby("station")[mean_fields].mean().mean().to_dict()
    cobs = w[mean_fields].mean().to_dict()
    for d in [sobs, cobs]:
        d["adaptive_minus_pchip"] = d["adaptive"] - d["pchip"]
        d["adaptive_minus_localtrend"] = d["adaptive"] - d["localtrend"]
    for method in METHODS:
        cobs[f"{method}_median"] = w[method].median()
        cobs[f"{method}_p90"] = w[method].quantile(.9)
        cobs[f"{method}_win_fraction_vs_pchip"] = (w[method] - w.pchip < -TIE_TOL).mean()
        cobs[f"{method}_tie_fraction_vs_pchip"] = ((w[method] - w.pchip).abs() <= TIE_TOL).mean()
    rows = []
    for design, rdf, obs in [("station_independent_equal_station", sr, sobs), ("shared_calendar_equal_gap", cr, cobs)]:
        for metric, value in obs.items():
            rows.append({"design": design, "metric": metric, "estimate": value,
                "lower_2_5_percentile": rdf[metric].quantile(.025),
                "upper_97_5_percentile": rdf[metric].quantile(.975),
                "replicates": reps, "seed": SEED, "block_days": 5,
                "nonoverlapping_calendar_blocks": 6,
                "interpretation": "descriptive_block_resampling_not_population_confidence"})
    bs = pd.DataFrame(rows)
    bs.to_csv(out / "bootstrap_summary_extended.csv", index=False)
    # A reviewer-friendly Table 4 combines the pooled descriptive distributions
    # and shared-calendar paired block intervals. All CIs use the same resamples.
    lookup = bs[bs.design.eq("shared_calendar_equal_gap")].set_index("metric")
    table_rows = []
    for method in METHODS:
        row = {"method": method}
        for label, field in [("mean", method), ("median", f"{method}_median"), ("p90", f"{method}_p90"), ("win_fraction", f"{method}_win_fraction_vs_pchip")]:
            z = lookup.loc[field]
            row[label] = z.estimate
            row[f"{label}_ci_low"] = z.lower_2_5_percentile
            row[f"{label}_ci_high"] = z.upper_97_5_percentile
        row["aggregation"] = "equal_gap"
        row["interval_type"] = "paired_shared_calendar_five_day_percentile"
        table_rows.append(row)
    pd.DataFrame(table_rows).to_csv(out / "table4_distribution_intervals.csv", index=False)
    return bs


def verify(inputs: dict, a: pd.DataFrame, wide: pd.DataFrame, summary: pd.DataFrame,
           profile_check: pd.DataFrame, bs: pd.DataFrame, config: dict, out: Path):
    checks = []
    def check(name, observed, expected, tol=0):
        passed = bool(abs(observed - expected) <= tol)
        checks.append({"check": name, "observed": observed, "expected": expected, "tolerance": tol, "passed": passed})
        if not passed:
            raise AssertionError(f"{name}: {observed} != {expected}")
    check("eligible_cases", len(a), 576)
    check("frozen_station_iqrs_match_profiles", len(profile_check), 5)
    check("legacy_mean_nmae_equal_gap", wide.adaptive.mean(), .06234680303129679, 1e-10)
    check("pchip_mean_nmae_equal_gap", wide.pchip.mean(), .08637894977854116, 1e-10)
    check("localtrend_mean_nmae_equal_gap", wide.localtrend.mean(), .05709692143955842, 1e-10)
    overall = summary[summary.scope.eq("overall")].set_index("gate")
    for label, expected in [(GATE_LEGACY, (541, 258, 238, 303, 10)), (GATE_MAIN, (558, 293, 275, 283, 14))]:
        for col, val in zip(["covered", "accepted", "accepted_covered", "rejected_covered", "accepted_primary_exceedances"], expected):
            check(f"{label}_{col}", int(overall.loc[label, col]), val)
    check("adaptive_wins_vs_pchip", int(((wide.adaptive - wide.pchip) < -TIE_TOL).sum()), 192)
    check("adaptive_ties_vs_pchip", int(((wide.adaptive - wide.pchip).abs() <= TIE_TOL).sum()), 281)
    # Compare extended bootstrap with archived prior results for shared metrics.
    root = inputs["config"].parents[2]
    old_station = root / "bootstrap_recheck/results/bootstrap_summary.csv"
    # root here is analysis; an explicit path avoids a script-location dependency.
    old_station = inputs["config"].parent.parent / "bootstrap_recheck/results/bootstrap_summary.csv"
    old_calendar = old_station.parent / "calendar_block_sensitivity_summary.csv"
    for path, design, estimate_col in [(old_station, "station_independent_equal_station", "observed_equal_station"), (old_calendar, "shared_calendar_equal_gap", "observed_pooled_windows")]:
        if not path.is_file():
            continue
        old = pd.read_csv(path)
        new = bs[bs.design.eq(design)].set_index("metric")
        for r in old.itertuples(index=False):
            mapped = {"adaptive_coverage": "legacy_covered", "adaptive_acceptance": "legacy_accepted"}.get(r.metric, r.metric)
            check(f"archived_{design}_{r.metric}_estimate", float(new.loc[mapped, "estimate"]), float(getattr(r, estimate_col)), 1e-10)
            if int(new.loc[mapped, "replicates"]) == int(r.replicates):
                check(f"archived_{design}_{r.metric}_lower", float(new.loc[mapped, "lower_2_5_percentile"]), float(r.bootstrap_2_5), 1e-10)
                check(f"archived_{design}_{r.metric}_upper", float(new.loc[mapped, "upper_97_5_percentile"]), float(r.bootstrap_97_5), 1e-10)
    check("protocol_hash_matches_frozen_config", int(sha256(inputs["protocol"]) == config["protocol_sha256"]), 1)
    for name, expected in config["frozen_input_sha256"].items():
        path = inputs["config"].parent / "frozen_inputs" / name
        check(f"frozen_input_hash_{name}", int(sha256(path) == expected), 1)
    pd.DataFrame(checks).to_csv(out / "verification_checks.csv", index=False)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--replicates", type=int, default=REPS)
    args = parser.parse_args()
    if args.replicates < 1: parser.error("replicates must be positive")
    root, out = args.repo_root.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    inputs, a, b, e, q, p, config, profile_check, wide, long = load_inputs(root)
    profile_check.to_csv(out / "normalizer_reconciliation.csv", index=False)
    wide.to_csv(out / "paired_method_cases.csv", index=False)
    methods = descriptive_methods(wide, long, out)
    cases, gates, legacy, main_gate = gate_summaries(a, out)
    figures(methods, gates, out)
    crossed_start_summary(root, out)
    bs = bootstrap(wide, legacy, main_gate, out, args.replicates)
    checks = verify(inputs, a, wide, gates, profile_check, bs, config, out)
    equal_gap = wide[METHODS].mean()
    equal_station = wide.groupby("station")[METHODS].mean().mean()
    short = wide[wide.gap_minutes <= 180]
    overall = gates[gates.scope.eq("overall")].set_index("gate")
    metrics = {
        "analysis_status": "retrospective_audit_and_descriptive_sensitivity",
        "eligible_cases": len(wide), "station_count": wide.station.nunique(),
        "equal_gap_method_nmae": equal_gap.to_dict(), "equal_station_method_nmae": equal_station.to_dict(),
        "relative_improvement_adaptive_vs_pchip_equal_gap_pct": 100 * (1 - equal_gap.adaptive / equal_gap.pchip),
        "relative_improvement_adaptive_vs_pchip_equal_station_pct": 100 * (1 - equal_station.adaptive / equal_station.pchip),
        "short_gap_30_180_n": len(short), "short_gap_30_180_adaptive": short.adaptive.mean(),
        "short_gap_30_180_pchip": short.pchip.mean(),
        "short_gap_30_180_adaptive_worse_pct": 100 * (short.adaptive.mean() / short.pchip.mean() - 1),
        "gates": overall.drop(columns=["station", "gap_minutes"], errors="ignore").to_dict(orient="index"),
        "verification_passed": all(row["passed"] for row in checks),
        "verification_count": len(checks),
    }
    # Convert nonfinite optional aggregate fields to JSON null, never NaN tokens.
    def clean(x):
        if isinstance(x, dict): return {k: clean(v) for k, v in x.items()}
        if isinstance(x, list): return [clean(v) for v in x]
        if isinstance(x, (float, np.floating)) and not np.isfinite(x): return None
        if isinstance(x, np.integer): return int(x)
        if isinstance(x, np.bool_): return bool(x)
        return x
    (out / "revision_metrics.json").write_text(json.dumps(clean(metrics), indent=2, allow_nan=False) + "\n")
    metadata = {
        "script": Path(__file__).name, "script_sha256": sha256(Path(__file__)),
        "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
        "seed": SEED, "replicates": args.replicates, "tie_tolerance_nmae": TIE_TOL,
        "input_hashes": {key: {"path": str(path.relative_to(root)), "sha256": sha256(path)} for key, path in inputs.items()},
        "interpretation": "No new observations; no retuning. Bootstrap intervals describe resampling of six archived five-day blocks, not population generalization.",
        "gate_note": "The released accepted_primary_gate column is the legacy station-q/0.15 gate. MAIN uses frozen conservative-q/0.30.",
        "physical_units_note": "Physical-unit errors are reported separately by station; localtrend MAE is recovered by multiplying NMAE by that case's verified frozen IQR.",
        "quantile_note": "Empirical medians/p90 and percentile bootstrap bounds use NumPy/pandas linear interpolation.",
        "zero_denominator_note": "Empty accepted strata have undefined coverage/risk (blank CSV or JSON null), not zero risk.",
        "limitations": ["Only five stations and one 30-day cohort.", "Only six calendar blocks; block length is fixed at the archived five days.", "Localtrend is a posthoc comparator.", "Conditional acceptance coverage is descriptive; no selective coverage guarantee.", "The 0.01-ft floor is a posthoc acceptance-allowance sensitivity, not an instrument accuracy specification or an uncertainty recalibration."]
    }
    (out / "run_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps({"output": str(out), "checks_passed": len(checks),
        "equal_station_adaptive": equal_station.adaptive, "equal_station_pchip": equal_station.pchip,
        "legacy_accepted": int(overall.loc[GATE_LEGACY, "accepted"]),
        "MAIN_accepted": int(overall.loc[GATE_MAIN, "accepted"])}))


if __name__ == "__main__":
    main()
