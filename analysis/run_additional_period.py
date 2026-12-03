#!/usr/bin/env python3
"""Additional June--December 2025 evaluation with a newly frozen design.

Three separate commands enforce chronology: freeze (2024 data only), acquire
(public provider responses), evaluate (preserved responses and frozen choices).
This is an additional retrospective period, not external preregistration or
proof that no researcher had ever inspected these dates before this execution.

python analysis/run_additional_period.py freeze --repo .
python analysis/run_additional_period.py acquire --repo .
python analysis/run_additional_period.py evaluate --repo .

The original May 2025 artifacts and their frozen inputs are never overwritten.
Dependencies: Python >=3.10, numpy, pandas, scipy. Network is used only by acquire.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import importlib.util
import io
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import diags
from scipy.sparse.linalg import splu

BASE = ["persistence", "linear", "pchip", "harmonic", "localtrend"]
POLICIES = BASE + ["original_selector", "expanded_selector"]
CANDIDATES = ["linear", "pchip", "harmonic", "localtrend"]
GAPS = [30, 60, 180, 360]
STARTS = {30: 2, 60: 7, 180: 12, 360: 17}
STATIONS = {"8518750": "NOAA", "8724580": "NOAA", "9414290": "NOAA",
            "USGS-01491000": "USGS", "USGS-01646500": "USGS"}
TSIDS = {"USGS-01491000": "e76f3d1ecbb2481f995d1ab3294b8119", "USGS-01646500": "8a83eb3a3cbc4087b0c201cf07c0c76d"}


def now(): return datetime.now(timezone.utc).isoformat()
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bytes_digest(b): return hashlib.sha256(b).hexdigest()
def dump(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def load_frozen(repo):
    path = repo / "analysis/phase20_output/frozen_inputs/phase18_frozen_reconstruction_source.py"
    spec = importlib.util.spec_from_file_location("additional_period_phase18", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@lru_cache(maxsize=256)
def local_solver(n, first, last, lam):
    weights = np.ones(n)
    weights[first:last] = 0
    D = diags([np.ones(n-2), -2*np.ones(n-2), np.ones(n-2)], [0, 1, 2], shape=(n-2, n), format="csc")
    H = diags(weights, 0, format="csc") + lam * (D.T @ D)
    return weights, splu(H.tocsc())


def predict_localtrend(y, seg, start, length, low=0, high=None):
    """Fixed lambda=20, up to 48 observed samples each side, masked weight zero."""
    high = len(y) if high is None else high
    stop = start + length
    if not (start-4 >= low and stop+3 < high and seg[start-4] == seg[stop+3]):
        raise ValueError("Insufficient contiguous context")
    region = seg[start]
    left, right = start-1, stop
    while left > low and seg[left-1] == region and start-left < 48:
        left -= 1
    while right < high-1 and seg[right+1] == region and right-stop+1 < 48:
        right += 1
    vals = np.asarray(y[left:right+1], dtype=float).copy()
    first, last = start-left, stop-left
    weights, solver = local_solver(len(vals), first, last, 20.0)
    # Explicitly erase hidden target values, including NaNs, before multiplication.
    vals[first:last] = 0
    return np.asarray(solver.solve(weights * vals)[first:last], dtype=float)


def predict(f18, y, seg, start, length, step, method, low=0, high=None):
    high = len(y) if high is None else high
    if method == "localtrend":
        return predict_localtrend(y, seg, start, length, low, high)
    return f18.predict(y, seg, start, length, step, method, bounds=(low, high))


def segment_ids(frame, step):
    dt = frame.timestamp.diff().dt.total_seconds().div(60)
    return (dt.isna() | dt.ne(step)).cumsum().to_numpy()


def phase19_positions(seg, length, cap, rng):
    n = len(seg)
    eligible = np.array([start for start in range(4, n-length-4) if seg[start-4] == seg[start+length+3]], dtype=int)
    rng.shuffle(eligible)
    chosen = []
    for start in eligible:
        if all((start+length+4 <= other) or (other+length+4 <= start) for other in chosen):
            chosen.append(int(start))
        if len(chosen) >= cap: break
    return sorted(chosen)


def q90(scores):
    x = np.sort(np.asarray(scores, dtype=float))
    rank = math.ceil((len(x)+1)*.9)
    if len(x) < rank: raise ValueError("Insufficient calibration for finite q90")
    return float(x[rank-1])


def historical_calibration(repo):
    """Load only 2024 MAIN calibration observations from the original raw ZIP."""
    records = []
    with zipfile.ZipFile(repo / "analysis/P4_19_results_to_upload.zip") as z:
        man = json.loads(z.read("phase19_output/acquisition_manifest.json"))
        for entry in man["entries"]:
            if entry["provider"] not in ("NOAA", "USGS") or entry["kind"] not in ("observations", "continuous"):
                continue
            raw = z.read("phase19_output/" + entry["file"])
            if bytes_digest(raw) != entry["sha256"]: raise ValueError("Historical source hash changed")
            doc = json.loads(raw)
            if entry["provider"] == "NOAA":
                rows = [{"timestamp": v["t"], "value": v["v"], "series": f"NOAA|{entry['station']}", "record_id": f"NOAA:{entry['station']}:{v['t']}"} for v in doc["data"] if v.get("v") not in (None, "")]
            else:
                rows = [{"timestamp": f["properties"]["time"], "value": f["properties"]["value"],
                    "series": f"USGS|{entry['station']}|{f['properties']['time_series_id']}", "record_id": f["id"]} for f in doc["features"]]
            for row in rows:
                t = pd.to_datetime(row["timestamp"], utc=True)
                if pd.Timestamp("2024-09-08T00:00Z") <= t < pd.Timestamp("2024-09-15T00:00Z"):
                    records.append({**row, "timestamp": t, "value": float(row["value"]), "provider": entry["provider"], "station": entry["station"], "source_sha": entry["sha256"]})
    df = pd.DataFrame(records).sort_values(["series", "timestamp"]).reset_index(drop=True)
    assert len(df) == 6384 and not df.duplicated(["series", "timestamp"]).any()
    return df


def plan_tasks():
    tasks = []
    for station, provider in STATIONS.items():
        for month in range(6, 13):
            last = calendar.monthrange(2025, month)[1]
            first_date, last_date = f"2025-{month:02d}-01", f"2025-{month:02d}-{last:02d}"
            if provider == "NOAA":
                params = {"begin_date": first_date.replace("-", ""), "end_date": last_date.replace("-", ""),
                    "station": station, "product": "water_level", "datum": "MSL", "units": "metric", "time_zone": "gmt", "format": "json", "application": "HydrometricAdditionalPeriod2025"}
                url = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?" + urllib.parse.urlencode(params)
            else:
                params = {"f": "json", "monitoring_location_id": station, "parameter_code": "00065",
                    "datetime": first_date+"T00:00:00Z/"+last_date+"T23:59:59Z", "limit": 10000}
                url = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/items?" + urllib.parse.urlencode(params)
            tasks.append({"task_id": f"{provider}_{station}_{month:02d}", "provider": provider, "station": station,
                "first_date": first_date, "last_date": last_date, "url": url,
                "basename": f"raw/{provider}/{station}_{first_date}_{last_date}"})
    return tasks


def freeze(repo, data):
    design = data / "design"
    if (design / "FREEZE_MANIFEST.json").exists():
        raise FileExistsError("Design already frozen. Do not overwrite; use preserved files.")
    if (data / "acquisition_manifest.json").exists() or any((data / "raw").rglob("*.json")):
        raise ValueError("Refuse to create an initial freeze after additional-period acquisition.")
    design.mkdir(parents=True, exist_ok=True)
    f18 = load_frozen(repo)
    histroot = repo / "historical/phase18"
    df = f18.load(histroot)
    df = df[df.provider.isin(["NOAA", "USGS"])].copy()
    profiles, series = f18.series_profiles(df)
    expected = pd.read_csv(repo / "analysis/phase20_output/frozen_inputs/phase18_series_profiles.csv")
    pp = profiles.merge(expected[["series", "training_iqr", "train_end"]], on="series", suffixes=("", "_frozen"), validate="one_to_one")
    assert len(pp) == 5 and np.allclose(pp.training_iqr, pp.training_iqr_frozen, rtol=1e-12, atol=1e-14)
    assert (pp.train_end == pp.train_end_frozen).all()
    protocol18 = json.loads((repo / "analysis/phase20_output/frozen_inputs/phase18_protocol.json").read_text())
    original = pd.read_csv(repo / "analysis/phase20_output/frozen_inputs/phase18_model_selection.csv")
    original = original[original.series.isin(series)].copy()
    training = []
    invariance = []
    for name, s in series.items():
        step, iqr = int(s["step"]), s["iqr"]
        for gap in GAPS:
            length = gap//step
            h = hashlib.sha256((name+"/train/"+str(gap)+"/"+str(protocol18["seed"])).encode()).digest()
            starts = f18.window_positions(s, "train", length, protocol18["max_nonoverlapping_windows_per_series_split_duration"], np.random.default_rng(int.from_bytes(h[:8], "big")))
            for j, start in enumerate(starts):
                truth = s["values"][start:start+length]
                for method in BASE:
                    pred = predict(f18, s["values"], s["segment"], start, length, step, method, 0, s["train_end"])
                    err = np.abs(pred-truth)
                    training.append({"series": name, "gap_minutes": gap, "window": j, "start_index": start,
                        "timestamp": s["g"].timestamp.iloc[start].isoformat(), "method": method,
                        "nmae": err.mean()/iqr, "rmse": np.sqrt(np.mean(err**2)), "max_abs_error": err.max()})
                    if j == 0:
                        yy = s["values"].copy(); yy[start:start+length] = np.nan
                        changed = predict(f18, yy, s["segment"], start, length, step, method, 0, s["train_end"])
                        same = bool(np.allclose(pred, changed, atol=1e-10, rtol=0))
                        invariance.append({"series": name, "gap_minutes": gap, "method": method, "unchanged_after_hidden_values_erased": same})
                        assert same
    tr = pd.DataFrame(training)
    scores = tr[tr.method.isin(CANDIDATES)].groupby(["series", "gap_minutes", "method"], as_index=False).agg(mean_training_nmae=("nmae", "mean"), n_training_windows=("window", "nunique"))
    scores["tie_order"] = scores.method.map({m: i for i, m in enumerate(CANDIDATES)})
    selected = scores.sort_values(["series", "gap_minutes", "mean_training_nmae", "tie_order"]).drop_duplicates(["series", "gap_minutes"])[["series", "gap_minutes", "method"]].rename(columns={"method": "expanded_method"})
    chosen = selected.merge(original[["series", "gap_minutes", "chosen_method"]], on=["series", "gap_minutes"], validate="one_to_one").rename(columns={"chosen_method": "original_method"})
    assert len(chosen) == 20
    # The same selection procedure without the new candidate must reproduce all
    # 20 archived choices before any additional-period data can be requested.
    old = scores[scores.method.ne("localtrend")].sort_values(["series", "gap_minutes", "mean_training_nmae", "tie_order"]).drop_duplicates(["series", "gap_minutes"])
    check = old.merge(original[["series", "gap_minutes", "chosen_method"]], on=["series", "gap_minutes"], validate="one_to_one")
    assert (check.method == check.chosen_method).all()
    caldf = historical_calibration(repo)
    original_lookup = {(r.series, r.gap_minutes): r.original_method for r in chosen.itertuples()}
    expanded_lookup = {(r.series, r.gap_minutes): r.expanded_method for r in chosen.itertuples()}
    cal = []
    for name, g in caldf.groupby("series", sort=True):
        g = g.sort_values("timestamp").reset_index(drop=True)
        y = g.value.to_numpy(float); step = 6 if name.startswith("NOAA|") else 15
        seg = segment_ids(g, step); iqr = series[name]["iqr"]
        for gap in GAPS:
            length = gap//step
            h = hashlib.sha256(f"{name}|cal|{gap}|20261106".encode()).digest()
            starts = phase19_positions(seg, length, 18, np.random.default_rng(int.from_bytes(h[:8], "big")))
            for j, start in enumerate(starts):
                truth = y[start:start+length]
                scale = f18.scale_from_visible(y, start, length, iqr)
                preds = {m: predict(f18, y, seg, start, length, step, m) for m in BASE}
                for label in POLICIES:
                    method = original_lookup[(name, gap)] if label == "original_selector" else expanded_lookup[(name, gap)] if label == "expanded_selector" else label
                    err = np.abs(preds[method]-truth)
                    cal.append({"series": name, "gap_minutes": gap, "window": j, "timestamp": g.timestamp.iloc[start].isoformat(),
                        "policy": label, "method": method, "nmae": err.mean()/iqr, "scaled_max_error": err.max()/scale})
    ca = pd.DataFrame(cal)
    quant = []
    for (label, gap), group in ca.groupby(["policy", "gap_minutes"]):
        pooled = q90(group.scaled_max_error)
        for name, sg in group.groupby("series"):
            station = q90(sg.scaled_max_error)
            quant.append({"series": name, "gap_minutes": gap, "policy": label, "n_station_calibration": len(sg),
                "n_pooled_calibration": len(group), "q_station": station, "q_pooled_MAIN": pooled, "q_conservative": max(station, pooled)})
    qt = pd.DataFrame(quant)
    frozen_q = pd.read_csv(repo / "analysis/phase20_output/frozen_inputs/phase19_interval_quantiles.csv")
    cq = qt[qt.policy.eq("original_selector")].merge(frozen_q[["series", "gap_minutes", "q_phase19_conservative"]], on=["series", "gap_minutes"])
    assert len(cq) == 20 and np.allclose(cq.q_conservative, cq.q_phase19_conservative, atol=1e-7, rtol=1e-10)
    # Use the exact archived multiplier bytes for the original-selector comparison.
    qdict = {(r.series, r.gap_minutes): r.q_phase19_conservative for r in frozen_q.itertuples()}
    mask = qt.policy.eq("original_selector")
    qt.loc[mask, "q_conservative"] = [qdict[(r.series, r.gap_minutes)] for r in qt[mask].itertuples()]
    for name, frame in [("training_cases.csv", tr), ("training_scores.csv", scores), ("selected_methods.csv", chosen),
                        ("calibration_cases.csv", ca), ("frozen_quantiles.csv", qt), ("profiles.csv", profiles),
                        ("preacquisition_invariance_checks.csv", pd.DataFrame(invariance)), ("original_quantile_reconciliation.csv", cq)]:
        frame.to_csv(design/name, index=False)
    cfg = {
        "design_version": "additional-period-v1", "created_utc": now(),
        "label": "newly_acquired_additional_retrospective_period",
        "external_preregistration": False, "first_ever_inspection_established": False,
        "dates": {"first": "2025-06-01", "last": "2025-12-31"}, "days": 214, "planned_windows": 4280,
        "stations": STATIONS, "USGS_fixed_time_series_ids": TSIDS,
        "source_units": {"NOAA": "m_relative_to_station_MSL", "USGS": "ft_relative_to_local_gage_zero"},
        "sampling_minutes": {"NOAA": 6, "USGS": 15}, "durations": GAPS, "utc_start_hours": STARTS,
        "masking": "each window independently; four visible context samples each side; continuous series required",
        "methods": BASE, "selection_candidates_in_tie_order": CANDIDATES,
        "selection_data": "original Phase18 training rows only, original seeded masks, cap12 per series/duration",
        "calibration_data": "2024-09-08 through 2024-09-14 only; original seeded masks, cap18 per series/duration",
        "localtrend": {"lambda": 20.0, "context_samples_each_side": 48, "masked_observation_weights": 0},
        "conservative_quantile": "max(station q90, pooled five-series MAIN q90), each policy and duration",
        "q90_rank": "ceil((n+1)*0.90), no interpolation; reject insufficient sample count",
        "gate": {"normalized_conservative_halfwidth_threshold": .30, "retuned": False,
                 "interpretation": "inherited allowance; no risk guarantee for newly expanded selector"},
        "quality": {"NOAA": "q=v AND f=0,0,0,0 AND finite value", "USGS": "Approved AND fixed timeseriesID AND parameter00065 AND unitft AND finite value"},
        "future_context": "retrospective; context within contiguous observed segment and entire additional period, never crossing natural gaps",
        "primary_aggregation": "mean per gap within each station, then equal average of five station means",
        "secondary_aggregation": "equal gap; also month/station/duration strata",
        "comparison_primary": "expanded_selector vs PCHIP; original_selector and fixed localtrend also reported",
        "error_tolerances": {"primary": {"NOAA": .05, "USGS": .1}, "secondary": {"NOAA": .1, "USGS": .2}},
        "bootstrap": {"seed": 20261203, "replicates": 2000, "block_days": 5,
                      "design": "nonoverlapping calendar blocks anchored June1; independently sample43blocks within eachstation; finalblock4days; equalstationmeans"},
        "exclusions": "all planned but ineligible windows logged; no outcome-based exclusion or subperiod selection",
        "limitations": ["Design follows previous May2025 exploratory findings.", "This does not establish original first-inspection chronology.", "Five fixed stations; seven months; no 12-month/more-station/flow-regime claim.", "No physical truth during natural outages."]
    }
    dump(design/"CONFIG.json", cfg)
    dump(design/"request_plan.json", {"created_utc": now(), "tasks": plan_tasks()})
    protocol_text = """# Additional-period evaluation frozen in this execution

The candidate set, 2024-only method selection, calibration multipliers, fixed
gate, full June--December 2025 evaluation period, quality rules, gap schedule,
aggregation, and resampling plan are saved before the acquisition command runs.
This local file and its hashes are not externally timestamped preregistration.
Previous May 2025 findings motivated the local-trend candidate, so the additional
period cannot retroactively make that earlier comparison confirmatory. We cannot
establish that no researcher ever inspected these dates before this execution.

The original selector uses the unchanged Phase18 choices and exact Phase19
conservative multipliers. The expanded selector chooses among linear, PCHIP,
harmonic, and fixed local trend using only original Phase18 training masks. Each
policy is calibrated on the original September 8--14 masks. The 0.30 allowance
is inherited without risk-screen tuning for the expanded selector. Its empirical
conditional coverage and selected error rates are reported, with no guarantee.

All 4,280 scheduled cases are accounted for. Comparisons use the same eligible
cases and each artificial mask is evaluated separately. Observation QA and
missing-context exclusions are recorded before scoring; no poor-error cases are
discarded. No additional-period readings are used to change methods, scales,
normalizers, multipliers, thresholds, or reporting dates.
"""
    (design/"PROTOCOL.md").write_text(protocol_text)
    input_paths = [repo / "historical/phase18/data/noaa_usgs_2024_canonical.csv", repo / "historical/phase18/data/ea_2026_canonical.csv",
                   repo / "analysis/P4_19_results_to_upload.zip"] + sorted((repo/"analysis/phase20_output/frozen_inputs").glob("*"))
    inputs = {str(p.relative_to(repo)): digest(p) for p in input_paths if p.is_file()}
    manifest = {"frozen_utc": now(), "engine_sha256": digest(Path(__file__)), "input_hashes": inputs,
                "design_hashes": {p.name: digest(p) for p in sorted(design.iterdir()) if p.is_file()},
                "note": "Local hash record before acquisition in this execution; no external timestamp or original first-inspection claim."}
    dump(design/"FREEZE_MANIFEST.json", manifest)
    print(json.dumps({"status": "FROZEN_BEFORE_ACQUISITION", "frozen_utc": manifest["frozen_utc"],
        "manifest_sha256": digest(design/"FREEZE_MANIFEST.json"), "training_windows": tr.window.size//len(BASE),
        "expanded_method_counts": chosen.expanded_method.value_counts().to_dict(), "design": str(design)}), flush=True)


def verify_freeze(repo, data):
    design = data/"design"
    manifest = json.loads((design/"FREEZE_MANIFEST.json").read_text())
    if digest(Path(__file__)) != manifest["engine_sha256"]:
        raise ValueError("Execution code differs from the preacquisition freeze. Do not silently amend.")
    for name, sha in manifest["design_hashes"].items():
        if digest(design/name) != sha: raise ValueError("Frozen design changed: "+name)
    for name, sha in manifest["input_hashes"].items():
        if digest(repo/name) != sha: raise ValueError("Frozen historical input changed: "+name)
    return manifest


def request_bytes(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "HydrometricResearchReproduction/1.0", "Accept": "application/json"}), timeout=50) as response:
                return response.read(), dict(response.headers), response.status
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == 2: raise
            time.sleep(1+attempt)


def acquire(repo, data):
    frozen = verify_freeze(repo, data)
    manpath = data/"acquisition_manifest.json"
    if manpath.exists():
        raise FileExistsError("Acquisition manifest already exists. Preserve the acquisition; do not refetch or overwrite.")
    tasks = json.loads((data/"design/request_plan.json").read_text())["tasks"]
    started = now()
    if started <= frozen["frozen_utc"]: raise ValueError("Clock inconsistent with freeze-before-acquisition")
    manifest = {"started_utc": started, "freeze_manifest_sha256": digest(data/"design/FREEZE_MANIFEST.json"),
                "status": "IN_PROGRESS", "tasks_planned": len(tasks), "tasks_completed": 0, "entries": [], "errors": []}
    dump(manpath, manifest)
    def one(task):
        url, pages, seen, entries = task["url"], 0, set(), []
        while url:
            if url in seen: raise ValueError("Repeated pagination link")
            seen.add(url); pages += 1
            request_started = now()
            raw, headers, status = request_bytes(url)
            retrieved = now(); doc = json.loads(raw)
            if task["provider"] == "NOAA":
                if "error" in doc or "data" not in doc: raise ValueError(str(doc)[:500])
                if str(doc.get("metadata", {}).get("id", "")) != task["station"]: raise ValueError("NOAA metadata station mismatch")
                n = len(doc["data"]); next_url = None
            else:
                if "features" not in doc: raise ValueError(str(doc)[:500])
                n = len(doc["features"])
                if doc.get("numberReturned", n) != n: raise ValueError("USGS numberReturned mismatch")
                links = [v["href"] for v in doc.get("links", []) if v.get("rel") == "next"]
                if len(links) > 1: raise ValueError("Multiple next pages")
                next_url = links[0] if links else None
                if next_url and urllib.parse.urlparse(next_url).netloc != "api.waterdata.usgs.gov": raise ValueError("Unexpected pagination host")
            rel = task["basename"] + f"_page{pages:03d}.json"
            path = data/rel; path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists(): raise FileExistsError(str(path))
            path.write_bytes(raw)
            entries.append({**task, "url": url, "file": rel, "page": pages, "request_started_utc": request_started,
                "retrieved_utc": retrieved, "sha256": bytes_digest(raw), "bytes": len(raw), "item_count": n,
                "http_status": status, "content_type": headers.get("Content-Type", ""), "response_date": headers.get("Date", "")})
            url = next_url
        return entries
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = {pool.submit(one, t): t for t in tasks}
        for future in as_completed(pending):
            task = pending[future]
            try:
                records = future.result()
                manifest["entries"].extend(records)
                manifest["tasks_completed"] += 1
                print(f"Acquired {task['task_id']}: {sum(r['item_count'] for r in records)} records", flush=True)
            except Exception as exc:
                manifest["errors"].append({"task_id": task["task_id"], "url": task["url"], "error": str(exc), "failed_utc": now()})
                print(f"FAILED {task['task_id']}: {exc}", flush=True)
            dump(manpath, manifest)
    manifest["finished_utc"] = now()
    manifest["entries"].sort(key=lambda x: (x["task_id"], x["page"]))
    manifest["status"] = "COMPLETE" if not manifest["errors"] and manifest["tasks_completed"] == len(tasks) else "INCOMPLETE"
    dump(manpath, manifest)
    pd.DataFrame([{k: e[k] for k in ["file", "sha256", "bytes", "retrieved_utc", "item_count"]} for e in manifest["entries"]]).to_csv(data/"SOURCE_SHA256.csv", index=False)
    print(json.dumps({"status": manifest["status"], "tasks_completed": manifest["tasks_completed"], "errors": len(manifest["errors"])}), flush=True)


def observations(data, manifest):
    records, exclusions = [], []
    for e in manifest["entries"]:
        path = data/e["file"]
        if digest(path) != e["sha256"] or path.stat().st_size != e["bytes"]: raise ValueError("Acquired source changed")
        doc = json.loads(path.read_text())
        provider, station = e["provider"], e["station"]
        rows = doc["data"] if provider == "NOAA" else doc["features"]
        if len(rows) != e["item_count"]: raise ValueError("Acquired item count changed")
        for j, r in enumerate(rows):
            reason = None
            if provider == "NOAA":
                t, val, series = pd.to_datetime(r["t"], utc=True), r.get("v"), f"NOAA|{station}"
                record_id = f"NOAA:{station}:{t.isoformat()}"
                if r.get("q") != "v" or r.get("f") != "0,0,0,0": reason = "NOAA_quality_flags"
                quality, qualifier, tsid = r.get("q"), r.get("f"), ""
                unit, reference = "m", f"NOAA:{station}:MSL"
            else:
                v = r["properties"]
                t, val, tsid = pd.to_datetime(v["time"], utc=True), v.get("value"), v["time_series_id"]
                series, record_id = f"USGS|{station}|{tsid}", str(r["id"])
                quality, qualifier = v.get("approval_status"), v.get("qualifier")
                unit, reference = v.get("unit_of_measure"), f"USGS:{station}:LOCAL_GAGE_ZERO"
                if v["monitoring_location_id"] != station or v["parameter_code"] != "00065": raise ValueError("Wrong USGS station/parameter")
                if tsid != TSIDS[station]: reason = "USGS_nonselected_time_series"
                elif unit != "ft": reason = "USGS_wrong_unit"
                elif quality != "Approved": reason = "USGS_not_approved"
            if not (e["first_date"] <= t.strftime("%Y-%m-%d") <= e["last_date"]): raise ValueError("Timestamp outside requested month")
            try: value = float(val)
            except (TypeError, ValueError): value = float("nan")
            if not np.isfinite(value): reason = "nonfinite_value"
            record = {"provider": provider, "station": station, "series": series, "timestamp": t,
                "value": value, "record_id": record_id, "quality": quality, "qualifier": qualifier,
                "unit": unit, "reference": reference, "time_series_id": tsid, "source_file": e["file"],
                "source_sha": e["sha256"], "source_url": e["url"], "source_row_index": j}
            if reason: exclusions.append({**record, "reason": reason})
            else: records.append(record)
    df = pd.DataFrame(records).sort_values(["series", "timestamp"]).reset_index(drop=True)
    if df.duplicated(["series", "timestamp"]).any() or df.record_id.duplicated().any(): raise ValueError("Ambiguous duplicate observation")
    return df, pd.DataFrame(exclusions)


def summarize(cases, exclusions, out):
    rows = []
    for policy, g in cases.groupby("policy"):
        groups = [("overall", {}, g)]
        for scope, keys in [("station", ["station"]), ("duration", ["gap_minutes"]), ("month", ["month"]), ("station_duration", ["station", "gap_minutes"]), ("station_month", ["station", "month"])]:
            for key, sg in g.groupby(keys):
                if not isinstance(key, tuple): key = (key,)
                groups.append((scope, dict(zip(keys, key)), sg))
        for scope, identity, sg in groups:
            acc = sg[sg.accepted]
            rej = sg[~sg.accepted]
            rows.append({"policy": policy, "scope": scope, **identity, "n": len(sg),
                "nmae_equal_gap": sg.nmae.mean(), "nmae_equal_station": sg.groupby("station").nmae.mean().mean(),
                "nrmse_equal_station": sg.groupby("station").nrmse.mean().mean(), "median_nmae": sg.nmae.median(), "p90_nmae": sg.nmae.quantile(.9),
                "covered": int(sg.covered.sum()), "coverage_equal_gap": sg.covered.mean(), "coverage_equal_station": sg.groupby("station").covered.mean().mean(),
                "accepted": len(acc), "acceptance_equal_gap": len(acc)/len(sg), "acceptance_equal_station": sg.groupby("station").accepted.mean().mean(),
                "accepted_covered": int(acc.covered.sum()), "accepted_coverage_equal_gap": acc.covered.mean(),
                "accepted_coverage_equal_station": acc.groupby("station").covered.mean().mean(), "stations_accepting": acc.station.nunique(),
                "rejected": len(rej), "rejected_covered": int(rej.covered.sum()), "rejected_coverage": rej.covered.mean(),
                "accepted_primary_exceedances": int(acc.over_primary.sum()), "accepted_primary_exceedance_fraction": acc.over_primary.mean(),
                "accepted_secondary_exceedances": int(acc.over_secondary.sum()), "accepted_secondary_exceedance_fraction": acc.over_secondary.mean()})
    summary = pd.DataFrame(rows)
    summary.to_csv(out/"method_gate_summary_all_strata.csv", index=False)
    summary[summary.scope.eq("overall")].to_csv(out/"method_gate_summary.csv", index=False)
    physical = cases.groupby(["policy", "station", "unit", "gap_minutes"], as_index=False).agg(
        n=("case_id", "size"), mean_mae=("mae", "mean"), mean_per_gap_rmse=("rmse", "mean"),
        mean_max_abs_error=("max_abs_error", "mean"), worst_max_abs_error=("max_abs_error", "max"))
    physical.to_csv(out/"physical_unit_errors.csv", index=False)
    # Paired additional-period mean-error bootstrap, defined before acquisition.
    wide = cases.pivot(index="case_id", columns="policy", values="nmae").reset_index()
    meta = cases[cases.policy.eq("expanded_selector")][["case_id", "station", "timestamp_start"]]
    wide = wide.merge(meta, on="case_id", validate="one_to_one")
    wide["block5"] = ((pd.to_datetime(wide.timestamp_start, utc=True)-pd.Timestamp("2025-06-01T00:00Z")).dt.days//5).astype(int)
    assert wide.block5.min() == 0 and wide.block5.max() == 42
    rng = np.random.default_rng(20261203)
    station_blocks = {s: [z.loc[z.block5.eq(b), POLICIES].to_numpy(float) for b in range(43)] for s, z in wide.groupby("station", sort=True)}
    samples = []
    for rep in range(2000):
        means = []
        for s, blocks in station_blocks.items():
            pick = rng.integers(0, 43, size=43)
            z = np.concatenate([blocks[b] for b in pick], axis=0)
            if not len(z): raise ValueError("No eligible cases in a resampled station")
            means.append(z.mean(axis=0))
        m = dict(zip(POLICIES, np.mean(means, axis=0)))
        m["expanded_minus_pchip"] = m["expanded_selector"]-m["pchip"]
        m["expanded_minus_original"] = m["expanded_selector"]-m["original_selector"]
        m["expanded_minus_localtrend"] = m["expanded_selector"]-m["localtrend"]
        samples.append({"replicate": rep, **m})
    boot = pd.DataFrame(samples); boot.to_csv(out/"bootstrap_replicates.csv", index=False)
    point = wide.groupby("station")[POLICIES].mean().mean().to_dict()
    point.update({"expanded_minus_pchip": point["expanded_selector"]-point["pchip"],
                  "expanded_minus_original": point["expanded_selector"]-point["original_selector"],
                  "expanded_minus_localtrend": point["expanded_selector"]-point["localtrend"]})
    pd.DataFrame([{"metric": k, "estimate_equal_station": v, "lower_2_5": boot[k].quantile(.025),
        "upper_97_5": boot[k].quantile(.975), "replicates": 2000, "seed": 20261203, "block_days": 5,
        "blocks": 43, "final_block_days": 4, "interpretation": "descriptive_resampling_no_population_generalization"} for k, v in point.items()]).to_csv(out/"bootstrap_summary.csv", index=False)
    return summary


def evaluate(repo, data, out):
    frozen = verify_freeze(repo, data)
    manifest = json.loads((data/"acquisition_manifest.json").read_text())
    if manifest["status"] != "COMPLETE" or manifest["errors"]: raise ValueError("Acquisition incomplete; do not silently evaluate a selected subset")
    if manifest["freeze_manifest_sha256"] != digest(data/"design/FREEZE_MANIFEST.json"): raise ValueError("Acquisition used different freeze")
    if manifest["started_utc"] <= frozen["frozen_utc"]: raise ValueError("Acquisition did not follow freeze")
    out.mkdir(parents=True, exist_ok=True)
    df, qa = observations(data, manifest)
    df.to_csv(out/"canonical_observations.csv", index=False)
    qa.to_csv(out/"excluded_observations.csv", index=False)
    chosen = pd.read_csv(data/"design/selected_methods.csv")
    profiles = pd.read_csv(data/"design/profiles.csv")
    qt = pd.read_csv(data/"design/frozen_quantiles.csv")
    iqrs = dict(zip(profiles.series, profiles.training_iqr))
    original = {(r.series, r.gap_minutes): r.original_method for r in chosen.itertuples()}
    expanded = {(r.series, r.gap_minutes): r.expanded_method for r in chosen.itertuples()}
    qs = {(r.series, r.gap_minutes, r.policy): r.q_conservative for r in qt.itertuples()}
    f18 = load_frozen(repo)
    rows, excluded, invariant = [], [], []
    availability = []
    for name in sorted(iqrs):
        frame = df[df.series.eq(name)].sort_values("timestamp").reset_index(drop=True)
        if frame.empty: raise ValueError("No quality-approved observations for frozen series: "+name)
        provider, station = frame.provider.iloc[0], frame.station.iloc[0]
        step = 6 if provider == "NOAA" else 15
        y = frame.value.to_numpy(float); seg = segment_ids(frame, step)
        pos = dict(zip(frame.timestamp, range(len(frame))))
        iqr = iqrs[name]
        expected_slots = 214*24*60//step
        availability.append({"series": name, "station": station, "provider": provider, "expected_slots": expected_slots,
            "usable_observations": len(frame), "unavailable_or_excluded_slots": expected_slots-len(frame), "unit": frame.unit.iloc[0]})
        for day in pd.date_range("2025-06-01", "2025-12-31", tz="UTC"):
            for gap in GAPS:
                start_time = day+pd.Timedelta(hours=STARTS[gap]); length = gap//step
                required = [start_time+pd.Timedelta(minutes=k*step) for k in range(-4, length+4)]
                absent = [t for t in required if t not in pos]
                cid = f"{name}|{day.date()}|{gap}"
                if absent:
                    excluded.append({"case_id": cid, "series": name, "station": station, "gap_minutes": gap,
                        "timestamp_start": start_time.isoformat(), "reason": "missing_or_QA_excluded_context_or_target",
                        "unavailable_required_slots": len(absent), "first_unavailable": absent[0].isoformat()})
                    continue
                start = pos[start_time]; stop = start+length
                if seg[start-4] != seg[stop+3]: raise ValueError("Eligible timestamp sequence crossed a segment")
                truth = y[start:stop].copy()
                scale = f18.scale_from_visible(y, start, length, iqr)
                preds = {m: predict(f18, y, seg, start, length, step, m) for m in BASE}
                for policy in POLICIES:
                    method = original[(name, gap)] if policy == "original_selector" else expanded[(name, gap)] if policy == "expanded_selector" else policy
                    err = np.abs(preds[method]-truth)
                    q = qs[(name, gap, policy)]; halfwidth = q*scale
                    rows.append({"case_id": cid, "series": name, "provider": provider, "station": station,
                        "timestamp_start": start_time.isoformat(), "month": start_time.strftime("%Y-%m"), "gap_minutes": gap,
                        "gap_samples": length, "policy": policy, "method": method,
                        "mae": err.mean(), "rmse": np.sqrt(np.mean(err**2)), "max_abs_error": err.max(),
                        "nmae": err.mean()/iqr, "nrmse": np.sqrt(np.mean(err**2))/iqr, "iqr_training": iqr,
                        "visible_scale": scale, "q_conservative": q, "halfwidth": halfwidth, "normalized_halfwidth": halfwidth/iqr,
                        "covered": bool(err.max() <= halfwidth+1e-12), "accepted": bool(halfwidth/iqr <= .30),
                        "over_primary": bool(err.max() > (.05 if provider == "NOAA" else .1)),
                        "over_secondary": bool(err.max() > (.1 if provider == "NOAA" else .2)),
                        "unit": frame.unit.iloc[0], "reference": frame.reference.iloc[0],
                        "left_record_id": frame.record_id.iloc[start-1], "right_record_id": frame.record_id.iloc[stop],
                        "left_source_sha": frame.source_sha.iloc[start-1], "right_source_sha": frame.source_sha.iloc[stop]})
                if day.day == 15 and gap == 180:
                    yy = y.copy(); yy[start:stop] = np.nan
                    for method in BASE:
                        changed = predict(f18, yy, seg, start, length, step, method)
                        same = bool(np.allclose(changed, preds[method], atol=1e-10, rtol=0))
                        invariant.append({"case_id": cid, "method": method, "unchanged_after_hidden_values_erased": same})
                        assert same
        print(f"Evaluated {station}", flush=True)
    cases, ex = pd.DataFrame(rows), pd.DataFrame(excluded)
    assert not cases.duplicated(["case_id", "policy"]).any()
    n = cases.case_id.nunique()
    assert n+len(ex) == 4280 and len(cases) == n*len(POLICIES)
    assert len(df) <= 195168 and df.station.nunique() == 5
    cases.to_csv(out/"case_scores.csv", index=False); ex.to_csv(out/"excluded_windows.csv", index=False)
    pd.DataFrame(availability).to_csv(out/"observation_availability.csv", index=False)
    pd.DataFrame(invariant).to_csv(out/"hidden_target_invariance_checks.csv", index=False)
    summary = summarize(cases, ex, out)
    top = summary[summary.scope.eq("overall")].set_index("policy")
    meta = {"analysis_status": "newly_acquired_additional_retrospective_period", "evaluated_utc": now(),
        "freeze_utc": frozen["frozen_utc"], "acquisition_started_utc": manifest["started_utc"],
        "acquisition_finished_utc": manifest["finished_utc"], "raw_records": sum(e["item_count"] for e in manifest["entries"]),
        "usable_observations": len(df), "qa_excluded_observations": len(qa), "planned_windows": 4280,
        "eligible_windows": n, "excluded_windows": len(ex), "invariance_checks": len(invariant),
        "freeze_manifest_sha256": digest(data/"design/FREEZE_MANIFEST.json"),
        "acquisition_manifest_sha256": digest(data/"acquisition_manifest.json"),
        "nmae_equal_station": top.nmae_equal_station.to_dict(),
        "nmae_equal_gap": top.nmae_equal_gap.to_dict(),
        "expanded_relative_reduction_vs_pchip_pct": 100*(1-top.loc["expanded_selector", "nmae_equal_station"]/top.loc["pchip", "nmae_equal_station"]),
        "external_preregistration": False, "original_first_inspection_established": False}
    dump(out/"run_summary.json", meta)
    print(json.dumps(meta, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["freeze", "acquire", "evaluate"])
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    repo = args.repo.resolve()
    data = (args.data_dir or repo/"additional_data/june_december_2025").resolve()
    out = (args.output or repo/"results/additional_period").resolve()
    if args.command == "freeze": freeze(repo, data)
    elif args.command == "acquire": acquire(repo, data)
    else: evaluate(repo, data, out)


if __name__ == "__main__": main()
