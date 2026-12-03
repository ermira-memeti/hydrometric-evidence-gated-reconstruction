#!/usr/bin/env python3
"""Source-QA cadence amendment, fixed before inspecting reconstruction outcomes.

Uses the unchanged original additional-period engine and preserved freeze.
Commands: amend (timestamps/QA only), evaluate --mode strict, evaluate --mode aligned.
Aligned means selecting actual observations at the original expected time grid;
no interpolation, averaging, imputation, or mixing of time-series identities.
"""
from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import run_additional_period as base
from run_additional_period import (BASE, POLICIES, CANDIDATES, GAPS, STARTS, STATIONS,
    TSIDS, now, digest, dump, load_frozen, predict, segment_ids, verify_freeze)
MODE = None


def observations(data, manifest):
    records, rejected = [], []
    for e in manifest["entries"]:
        path=data/e["file"]
        if digest(path)!=e["sha256"] or path.stat().st_size!=e["bytes"]:
            raise ValueError("Acquired source changed")
        doc=json.loads(path.read_text()); provider=e["provider"]; station=e["station"]
        rows=doc["data"] if provider=="NOAA" else doc["features"]
        if len(rows)!=e["item_count"]:raise ValueError("Acquired item count changed")
        for j,r in enumerate(rows):
            reason=None
            if provider=="NOAA":
                t,val,series=r["t"],r.get("v"),f"NOAA|{station}"
                rid=f"NOAA:{station}:{t}";quality=r.get("q");qualifier=r.get("f")
                tsid="";unit="m";reference=f"NOAA:{station}:MSL"
                if quality!="v" or qualifier!="0,0,0,0":reason="NOAA_quality_flags"
            else:
                v=r["properties"];t=v["time"];val=v.get("value");tsid=v["time_series_id"]
                series=f"USGS|{station}|{tsid}";rid=str(r["id"])
                quality=v.get("approval_status");qualifier=v.get("qualifier")
                unit=v.get("unit_of_measure");reference=f"USGS:{station}:LOCAL_GAGE_ZERO"
                if v["monitoring_location_id"]!=station or v["parameter_code"]!="00065":raise ValueError("Wrong USGS station/parameter")
                if tsid!=TSIDS[station]:reason="USGS_nonselected_time_series"
                elif unit!="ft":reason="USGS_wrong_unit"
                elif quality!="Approved":reason="USGS_not_approved"
            if not(e["first_date"]<=t[:10]<=e["last_date"]):raise ValueError("Timestamp outside requested month")
            try:value=float(val)
            except (TypeError,ValueError):value=float("nan")
            if not np.isfinite(value):reason="nonfinite_value"
            rec={"provider":provider,"station":station,"series":series,"timestamp":t,
                "value":value,"record_id":rid,"quality":quality,"qualifier":qualifier,
                "unit":unit,"reference":reference,"time_series_id":tsid,"source_file":e["file"],
                "source_sha":e["sha256"],"source_row_index":j}
            if reason:rejected.append({**rec,"reason":reason})
            else:records.append(rec)
    df=pd.DataFrame(records);df["timestamp"]=pd.to_datetime(df.timestamp,utc=True,format="mixed")
    df=df.sort_values(["series","timestamp"]).reset_index(drop=True)
    if df.duplicated(["series","timestamp"]).any() or df.record_id.duplicated().any():raise ValueError("Ambiguous duplicates")
    return df,pd.DataFrame(rejected)


def check_amendment(repo,data):
    base.verify_freeze(repo,data)
    a=data/"cadence_amendment"
    m=json.loads((a/"FREEZE_MANIFEST.json").read_text())
    if digest(Path(__file__))!=m["amended_engine_sha256"]:raise ValueError("Cadence amendment engine changed")
    for rel,sha in m["amendment_hashes"].items():
        if digest(a/rel)!=sha:raise ValueError("Cadence amendment changed")
    if digest(data/"acquisition_manifest.json")!=m["acquisition_manifest_sha256"]:raise ValueError("Acquisition manifest changed")
    return m


def amend(repo,data):
    base.verify_freeze(repo,data)
    a=data/"cadence_amendment";a.mkdir(parents=True,exist_ok=True)
    if (a/"FREEZE_MANIFEST.json").exists():raise FileExistsError("Cadence amendment already fixed")
    m=json.loads((data/"acquisition_manifest.json").read_text())
    if m["status"]!="COMPLETE":raise ValueError("Acquisition incomplete")
    # This audit uses times/series/quality metadata only, never reconstruction errors.
    rows=[]
    for e in m["entries"]:
        raw=data/e["file"]
        if digest(raw)!=e["sha256"]:raise ValueError("Raw source changed")
        doc=json.loads(raw.read_text())
        if e["provider"]=="NOAA":
            rr=[(x["t"],f"NOAA|{e['station']}",x.get("q"),x.get("f")) for x in doc["data"]]
        else:
            rr=[(x["properties"]["time"],f"USGS|{e['station']}|{x['properties']['time_series_id']}",x["properties"].get("approval_status"),x["properties"].get("qualifier")) for x in doc["features"]]
        rows += [{"timestamp":t,"series":s,"station":e["station"],"provider":e["provider"],"quality":q,"qualifier":f} for t,s,q,f in rr]
    d=pd.DataFrame(rows);d["timestamp"]=pd.to_datetime(d.timestamp,utc=True,format="mixed")
    d=d.sort_values(["series","timestamp"])
    counts=[];changes=[]
    for series,g in d.groupby("series"):
        dt=g.timestamp.diff().dt.total_seconds().div(60)
        for step,n in dt.value_counts().sort_index().items():
            counts.append({"series":series,"delta_minutes":step,"count":int(n)})
        for step in dt.dropna().unique():
            changes.append({"series":series,"observed_delta_minutes":float(step),"first_right_timestamp":g.loc[dt.eq(step),"timestamp"].iloc[0].isoformat()})
    pd.DataFrame(counts).to_csv(a/"source_cadence_counts.csv",index=False)
    pd.DataFrame(changes).to_csv(a/"source_cadence_first_occurrences.csv",index=False)
    cfg={"amended_utc":now(),"reason":"Same approved Potomac time-series ID changes from15min to5min duringJune2025; original cadence eligibility must not silently use5min rows as15min indices.",
        "observed_first_5min_right_timestamp_Potomac":"2025-06-26T13:20:00+00:00",
        "outcomes_inspected_at_amendment":False,"prior_evaluation_attempt":"Started input ingestion then interrupted; no case score files or summary metrics produced or inspected.",
        "strict":"Retain all approved source rows; exclude any mask whose required15min target/context sequence is not contiguous at frozen cadence. Correct fail-fast implementation to record an exclusion.",
        "aligned":"Select only actual approved same-series observations whose UTC timestamps are exactly on original6min NOAA or15minUSGS grid, with second/microsecond zero. No averaging/interpolation/merging. Record omitted off-grid observations. Apply identical frozen selectors/calibration/thresholds.",
        "reporting":"Alignedgrid analysis explicitly amended after sourceQA before scoring; strict-original-cadence results retained as sensitivity. Do not claim amendment predated source acquisition.",
        "aggregation":"Within-station then across supported stations. Every stratum reports its actual station count; incomplete-month station means not represented as5stations.",
        "strict_bootstrap_empty_station":"Retain43block draws perstation asplanned. A replicate with no eligible cases for one station is undefined and retainedasNaN. Report validreplicatecount; bounds conditionalondefinedreplicates, not silently redrawn.",
        "unchanged":["2024 training windows","selected methods","calibration masks","calibration quantiles","normalizers","gate0.30","gap durations/start times","evaluation dates","predictor formulas"]}
    dump(a/"CONFIG.json",cfg)
    note="""# Source-QA cadence amendment before scoring

All35monthlysource requests succeeded after the originalfreeze. Source timestamps
then showed Potomac changing to5min observations in the same fixedtime-seriesID;
the first5min transition ends2025-06-26T13:20UTC. The original15min implementation
could fail rather than recording a cadence-ineligible mask. The firstevaluation
attempt was interrupted duringinput ingestion; no reconstruction outcomes were
produced orinspected before fixing this amendment.

The strict run records those windows as excluded under the originalcadence rule.
The aligned run retains actual approved values at00/15/30/45 minutes forUSGS,
and the existing6min grid forNOAA. It does not interpolate, average, or invent
observations. All selectors,2024 calibration,normalizers,gates,dates,and masks
remain fixed. Both runs and their exclusionsare reported. This amendment was
fixed AFTERsourceQA but BEFOREoutcome scoring; it is not externalpreregistration.
"""
    (a/"PROTOCOL.md").write_text(note)
    fm={"frozen_utc":now(),"amended_engine_sha256":digest(Path(__file__)),"original_engine_sha256":digest(Path(base.__file__)),
        "original_freeze_manifest_sha256":digest(data/"design/FREEZE_MANIFEST.json"),"acquisition_manifest_sha256":digest(data/"acquisition_manifest.json"),
        "amendment_hashes":{p.name:digest(p) for p in sorted(a.iterdir()) if p.is_file()}}
    dump(a/"FREEZE_MANIFEST.json",fm)
    print(json.dumps({"status":"SOURCE_QA_AMENDMENT_FROZEN_BEFORE_SCORING","frozen_utc":fm["frozen_utc"],"sha256":digest(a/"FREEZE_MANIFEST.json")}),flush=True)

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
            rows.append({"policy": policy, "scope": scope, **identity, "n": len(sg), "n_stations_with_cases": sg.station.nunique(),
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
            means.append(z.mean(axis=0) if len(z) else np.full(len(POLICIES), np.nan))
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
        "blocks": 43, "final_block_days": 4, "valid_replicates": int(boot[k].notna().sum()), "undefined_replicates": int(boot[k].isna().sum()), "interpretation": "descriptive_resampling_no_population_generalization"} for k, v in point.items()]).to_csv(out/"bootstrap_summary.csv", index=False)
    return summary


def evaluate(repo, data, out):
    frozen = verify_freeze(repo, data)
    amendment = check_amendment(repo, data)
    manifest = json.loads((data/"acquisition_manifest.json").read_text())
    if manifest["status"] != "COMPLETE" or manifest["errors"]: raise ValueError("Acquisition incomplete; do not silently evaluate a selected subset")
    if manifest["freeze_manifest_sha256"] != digest(data/"design/FREEZE_MANIFEST.json"): raise ValueError("Acquisition used different freeze")
    if manifest["started_utc"] <= frozen["frozen_utc"]: raise ValueError("Acquisition did not follow freeze")
    out.mkdir(parents=True, exist_ok=True)
    df, qa = observations(data, manifest)
    raw_approved_n = len(df)
    grid_minutes = np.where(df.provider.eq("NOAA"), 6, 15)
    on_grid = (df.timestamp.dt.minute.to_numpy() % grid_minutes == 0) & df.timestamp.dt.second.eq(0).to_numpy() & df.timestamp.dt.microsecond.eq(0).to_numpy()
    off_grid = df.loc[~on_grid].copy()
    off_grid.to_csv(out/"off_grid_observations.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    if MODE == "aligned": df = df.loc[on_grid].reset_index(drop=True)
    df.to_csv(out/"canonical_observations.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    qa.to_csv(out/"excluded_observations.csv.gz",index=False,compression={"method":"gzip","mtime":0})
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
            "usable_observations": len(frame), "observations_on_expected_grid": int(((frame.timestamp.dt.minute % step)==0).sum()), "unavailable_or_excluded_grid_slots": expected_slots-int(((frame.timestamp.dt.minute % step)==0).sum()), "unit": frame.unit.iloc[0]})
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
                if seg[start-4] != seg[stop+3] or any(pos[t] != start+k-4 for k,t in enumerate(required)):
                    excluded.append({"case_id": cid,"series":name,"station":station,"gap_minutes":gap,
                        "timestamp_start":start_time.isoformat(),"reason":"cadence_changed_or_nonuniform_required_sequence",
                        "unavailable_required_slots":0,"first_unavailable":""})
                    continue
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
    assert df.station.nunique() == 5
    if MODE == "aligned": assert len(df) <= 195168
    cases.to_csv(out/"case_scores.csv", index=False); ex.to_csv(out/"excluded_windows.csv", index=False)
    pd.DataFrame(availability).to_csv(out/"observation_availability.csv", index=False)
    pd.DataFrame(invariant).to_csv(out/"hidden_target_invariance_checks.csv", index=False)
    summary = summarize(cases, ex, out)
    top = summary[summary.scope.eq("overall")].set_index("policy")
    meta = {"analysis_status": "newly_acquired_additional_retrospective_period", "cadence_mode": MODE, "cadence_amendment_frozen_utc": amendment["frozen_utc"], "off_grid_records":len(off_grid), "approved_raw_observations":raw_approved_n, "evaluated_utc": now(),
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
    global MODE
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=["amend","evaluate"])
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--data-dir",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--mode",choices=["strict","aligned"],default="aligned")
    a=p.parse_args();repo=a.repo.resolve();data=(a.data_dir or repo/"additional_data/june_december_2025").resolve()
    MODE=a.mode
    if a.command=="amend":amend(repo,data)
    else:evaluate(repo,data,(a.output or repo/f"results/additional_period_{MODE}").resolve())
if __name__=="__main__":main()
