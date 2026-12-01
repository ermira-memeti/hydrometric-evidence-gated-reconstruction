#!/usr/bin/env python3
"""Reproducible retrospective missing-observation benchmark, not a sensor-accuracy experiment."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator

METHODS = ("persistence", "linear", "pchip", "harmonic")
ADAPTIVE_CANDIDATES = ("linear", "pchip", "harmonic")


def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()


def load(root: Path):
    a=pd.read_csv(root/"data/noaa_usgs_2024_canonical.csv",dtype={"station":str})
    b=pd.read_csv(root/"data/ea_2026_canonical.csv",dtype={"station":str})
    a["series"]=np.where(a.provider.eq("NOAA"),"NOAA|"+a.station,"USGS|"+a.station+"|"+a.time_series_id.fillna(""))
    b["series"]="EA|"+b.station+"|"+b.measure_uri
    a["qa_status"] = a.qa
    df=pd.concat([
        a[["record_id","provider","station","series","timestamp_utc","value","unit","quantity","reference","qa_status","source_file","source_sha","source_url"]],
        b.assign(quantity=b.property)[["record_id","provider","station","series","timestamp_utc","value","unit","quantity","reference","qa_status","source_file","source_sha","source_url"]]
    ],ignore_index=True)
    df["timestamp"]=pd.to_datetime(df.timestamp_utc,utc=True)
    df["value"]=pd.to_numeric(df.value,errors="raise")
    if df.record_id.duplicated().any():raise ValueError("Duplicate record identifiers")
    if df.duplicated(["series","timestamp"]).any():raise ValueError("Ambiguous series/timestamp identifier")
    if df["value"].isna().any():raise ValueError("Nonfinite values")
    if df[["series","reference","unit","source_sha","source_url"]].isna().any().any():raise ValueError("Missing provenance fields")
    return df.sort_values(["series","timestamp"]).reset_index(drop=True)


def series_profiles(df):
    profiles=[]; series={}
    for name,g in df.groupby("series",sort=True):
        g=g.sort_values("timestamp").reset_index(drop=True)
        diffs=g.timestamp.diff().dt.total_seconds().div(60)
        step=float(diffs.dropna().mode().iloc[0]); assert step in (6,15)
        seg=(diffs.isna()|diffs.ne(step)).cumsum().astype(int).to_numpy()
        # Chronological split. Boundaries are by observed row, not by injected masks.
        n=len(g); train_end=int(np.floor(n*.5)); cal_end=int(np.floor(n*.75))
        train_iqr=float(np.subtract(*np.percentile(g.value.iloc[:train_end],[75,25])))
        if train_iqr<=0:raise ValueError("Zero IQR "+name)
        gaps=diffs[(diffs.notna()) & (diffs>step)]
        profiles.append(dict(series=name,provider=g.provider.iloc[0],station=g.station.iloc[0],unit=g.unit.iloc[0],reference=g.reference.iloc[0],n=n,step_minutes=step,segments=int(len(np.unique(seg))),unobserved_slots_between_archived_runs=int(sum(round(v/step)-1 for v in gaps)),train_end=train_end,cal_end=cal_end,training_iqr=train_iqr,first=str(g.timestamp.iloc[0]),last=str(g.timestamp.iloc[-1]),n_source_files=g.source_sha.nunique()))
        series[name] = dict(g=g,values=g.value.to_numpy(dtype=float),times=g.timestamp,segment=seg,step=step,train_end=train_end,cal_end=cal_end,iqr=train_iqr)
    return pd.DataFrame(profiles),series


def window_positions(s, split, length, cap, rng):
    n=len(s["values"])
    low,high={"train":(0,s["train_end"]),"cal":(s["train_end"],s["cal_end"]),"test":(s["cal_end"],n)}[split]
    seq=s["segment"]
    eligible=[]
    for start in range(max(4,low+4),min(high,n)-length+1):
        last=start+length-1
        if last+4>=high or last+4>=n:continue
        if not (seq[start-4]==seq[last+4]):continue
        eligible.append(start)
    # pre-determined seeded sampling without overlapping masks within each split and duration.
    eligible=np.asarray(eligible,dtype=int)
    rng.shuffle(eligible)
    chosen=[]
    for start in eligible:
        if all((start+length+2<=other) or (other+length+2<=start) for other in chosen):
            chosen.append(int(start))
        if len(chosen)>=cap:break
    return sorted(chosen)


def predict(y,seg,start,length,step,method,bounds=None):
    stop=start+length
    low,high=(0,len(y)) if bounds is None else bounds
    if not (start-4>=low and stop+3<high and seg[start-4]==seg[stop+3]):
        raise ValueError("Gap crosses natural discontinuity or lacks context")
    left=y[start-1];right=y[stop]
    if method=="persistence":return np.repeat(left,length)
    if method=="linear":return np.interp(np.arange(start,stop),[start-1,stop],[left,right])
    if method=="pchip":
        xs=np.r_[np.arange(start-4,start),np.arange(stop,stop+4)]
        return PchipInterpolator(xs,y[xs])(np.arange(start,stop))
    if method=="harmonic":
        segid=seg[start];l=start-1;r=stop
        while l>low and seg[l-1]==segid:l-=1
        while r<high-1 and seg[r+1]==segid:r+=1
        span=int(round(24*60/step))
        idx=np.r_[np.arange(max(l,start-span),start),np.arange(stop,min(r+1,stop+span))]
        if len(idx)<20:return predict(y,seg,start,length,step,"linear",bounds=bounds)
        center=(start+stop-1)/2
        def design(v):
            t=(np.asarray(v)-center)*step/60
            return np.column_stack([np.ones(len(t)),t,np.sin(2*np.pi*t/12.42),np.cos(2*np.pi*t/12.42),np.sin(2*np.pi*t/24),np.cos(2*np.pi*t/24)])
        x=design(idx)
        coef=np.linalg.lstsq(x,y[idx],rcond=None)[0]
        return design(np.arange(start,stop))@coef
    raise ValueError(method)


def scale_from_visible(y,start,length,iqr):
    # A source-only, visible-boundary feature. No truth from the masked gap.
    left=y[start-1];right=y[start+length]
    return max(iqr*0.025, iqr*0.05 + abs(float(right-left))*.5)


def create_cases(series, protocol):
    records=[]
    for name,s in series.items():
        for minutes in protocol["gap_minutes"]:
            length=int(round(minutes/s["step"]))
            if abs(length*s["step"]-minutes)>1e-6:raise ValueError("Noninteger target gap")
            for split in ("train","cal","test"):
                # split seed is stable even if series/order changes.
                dig=hashlib.sha256((name+"/"+split+"/"+str(minutes)+"/"+str(protocol["seed"])).encode()).digest()
                rng=np.random.default_rng(int.from_bytes(dig[:8],"big"))
                starts=window_positions(s,split,length,protocol["max_nonoverlapping_windows_per_series_split_duration"],rng)
                n=len(s["values"])
                low,high={"train":(0,s["train_end"]),"cal":(s["train_end"],s["cal_end"]),"test":(s["cal_end"],n)}[split]
                for i,start in enumerate(starts):
                    stop=start+length
                    for method in METHODS:
                        pred=predict(s["values"],s["segment"],start,length,s["step"],method,bounds=(low,high))
                        truth=s["values"][start:stop].copy()
                        delta=pred-truth
                        if len(delta)!=length:raise AssertionError("Length mismatch")
                        records.append(dict(case_id=f"{name}|{minutes}m|{split}|{i:03d}",series=name,provider=s["g"].provider.iloc[0],station=s["g"].station.iloc[0],unit=s["g"].unit.iloc[0],reference=s["g"].reference.iloc[0],split=split,gap_minutes=minutes,gap_samples=length,start_index=start,start_timestamp=s["g"].timestamp_utc.iloc[start],end_timestamp=s["g"].timestamp_utc.iloc[stop-1],method=method,mae=float(np.mean(abs(delta))),rmse=float(np.sqrt(np.mean(delta**2))),max_abs_error=float(np.max(abs(delta))),iqr=s["iqr"],normalized_mae=float(np.mean(abs(delta))/s["iqr"]),normalized_rmse=float(np.sqrt(np.mean(delta**2))/s["iqr"]),local_scale=scale_from_visible(s["values"],start,length,s["iqr"]),truth_json=json.dumps(np.round(truth,8).tolist()),prediction_json=json.dumps(np.round(pred,8).tolist()),hidden_record_ids=json.dumps(s["g"].record_id.iloc[start:stop].tolist()),left_record_id=s["g"].record_id.iloc[start-1],right_record_id=s["g"].record_id.iloc[stop],left_value=float(s["values"][start-1]),right_value=float(s["values"][stop]),source_sha=s["g"].source_sha.iloc[start-1],source_url=s["g"].source_url.iloc[start-1],left_source_sha=s["g"].source_sha.iloc[start-1],right_source_sha=s["g"].source_sha.iloc[stop],left_source_url=s["g"].source_url.iloc[start-1],right_source_url=s["g"].source_url.iloc[stop]))
    return pd.DataFrame.from_records(records)


def choose_methods(cases):
    train=cases[(cases.split=="train") & cases.method.isin(ADAPTIVE_CANDIDATES)]
    means=train.groupby(["series","gap_minutes","method"],as_index=False).agg(train_mean_normalized_mae=("normalized_mae","mean"),n_train_windows=("case_id","nunique"))
    means["order"]=means.method.map({x:i for i,x in enumerate(ADAPTIVE_CANDIDATES)})
    means=means.sort_values(["series","gap_minutes","train_mean_normalized_mae","order"])
    selected=means.drop_duplicates(["series","gap_minutes"])[["series","gap_minutes","method"]].rename(columns={"method":"chosen_method"})
    return selected.reset_index(drop=True),means.drop(columns="order")


def calibrated_intervals(cases,selected,protocol):
    adv=cases.merge(selected,on=["series","gap_minutes"])
    adv=adv[adv.method==adv.chosen_method].copy()
    adv["scaled_max_residual"]=adv.max_abs_error/adv.local_scale
    cal=adv[adv.split=="cal"]
    qq=[]
    for duration,g in cal.groupby("gap_minutes"):
        vals=np.sort(g.scaled_max_residual.to_numpy())
        n=len(vals); ix=min(n-1,math.ceil((n+1)*(1-protocol["interval_alpha"]))-1)
        qq.append(dict(gap_minutes=int(duration),quantile_multiplier=float(vals[ix]),n_calibration_windows=n,nominal_coverage=1-protocol["interval_alpha"],calibration_rule="pooled duration-specific max-gap standardized residual quantile"))
    q=pd.DataFrame(qq)
    adv=adv.merge(q,on="gap_minutes",how="left")
    adv["interval_halfwidth"]=adv.quantile_multiplier*adv.local_scale
    adv["normalized_halfwidth"]=adv.interval_halfwidth/adv.iqr
    adv["full_gap_interval_covered"]=adv.max_abs_error<=adv.interval_halfwidth+1e-12
    adv["accepted"]=adv.normalized_halfwidth <= protocol["risk_threshold_fraction_of_training_iqr"]
    adv["unreliable_by_predeclared_error_threshold"]=adv.max_abs_error/adv.iqr > protocol["risk_threshold_fraction_of_training_iqr"]
    return adv,q


def metrics(cases,adaptive,q,protocol):
    tst=cases[cases.split=="test"]
    def summary(g):
        return pd.Series(dict(n_windows=int(g.case_id.nunique()),n_points=int(g.gap_samples.sum()),mean_window_normalized_mae=g.normalized_mae.mean(),mean_window_normalized_rmse=g.normalized_rmse.mean(),median_window_normalized_mae=g.normalized_mae.median(),max_window_normalized_error=g.max_abs_error.div(g.iqr).max()))
    baseline=tst.groupby(["method","gap_minutes"]).apply(summary,include_groups=False).reset_index()
    base_overall=tst.groupby(["method"]).apply(summary,include_groups=False).reset_index()
    proposed=adaptive[adaptive.split=="test"].copy()
    adaptive_all=proposed.groupby("gap_minutes").apply(summary,include_groups=False).reset_index();adaptive_all["method"]="adaptive_all"
    adaptive_overall=summary(proposed).to_dict();adaptive_overall["method"]="adaptive_all"
    scores=pd.concat([baseline,adaptive_all],ignore_index=True)
    overall=pd.concat([base_overall,pd.DataFrame([adaptive_overall])],ignore_index=True)
    gate=[]
    for (duration),g in proposed.groupby("gap_minutes"):
        accepted=g[g.accepted]
        gate.append(dict(gap_minutes=duration,n_test_windows=len(g),accepted_windows=len(accepted),abstained_windows=len(g)-len(accepted),acceptance_rate=float(g.accepted.mean()),full_gap_interval_coverage=float(g.full_gap_interval_covered.mean()),mean_full_interval_width_normalized_iqr=float((2*g.normalized_halfwidth).mean()),accepted_normalized_mae=float(accepted.normalized_mae.mean()) if len(accepted) else None,accepted_unreliable_count=int(accepted.unreliable_by_predeclared_error_threshold.sum()),accepted_unreliable_fraction=float(accepted.unreliable_by_predeclared_error_threshold.mean()) if len(accepted) else None,all_unreliable_fraction=float(g.unreliable_by_predeclared_error_threshold.mean())))
    gate=pd.DataFrame(gate)
    sens=[]
    for fraction in protocol["risk_sensitivity_fractions_of_training_iqr"]:
        for duration,g in proposed.groupby("gap_minutes"):
            sel=g[g.normalized_halfwidth<=fraction]
            sens.append(dict(threshold_fraction_of_iqr=fraction,gap_minutes=duration,n_test_windows=len(g),accepted=len(sel),acceptance_rate=len(sel)/len(g),unsafe_accepted=int((sel.max_abs_error/sel.iqr>fraction).sum()),unsafe_fraction=float((sel.max_abs_error/sel.iqr>fraction).mean()) if len(sel) else None))
    sens=pd.DataFrame(sens)
    return scores,overall,gate,sens


def plot_all(root,method_scores,gate,overall,series,adaptive):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig=root/"figures";fig.mkdir(exist_ok=True)
    p=method_scores.pivot(index="gap_minutes",columns="method",values="mean_window_normalized_mae")
    ax=p[[x for x in ("persistence","linear","pchip","harmonic","adaptive_all") if x in p]].plot(marker="o",figsize=(9,5))
    ax.set(xlabel="Artificially masked gap (minutes)",ylabel="Mean per-window MAE / training-series IQR",title="Retrospective reconstruction | held-out test windows")
    ax.grid(True,alpha=.25); ax.figure.tight_layout(); ax.figure.savefig(fig/"baseline_error_by_gap.png",dpi=170);plt.close(ax.figure)
    fig2,axes=plt.subplots(1,2,figsize=(10,4))
    axes[0].bar(gate.gap_minutes.astype(str),gate.acceptance_rate)
    axes[0].set(xlabel="Gap minutes",ylabel="Retained-window fraction",title="Evidence gate: coverage (not accuracy)",ylim=(0,1))
    axes[1].bar(gate.gap_minutes.astype(str),gate.full_gap_interval_coverage)
    axes[1].axhline(.9,linestyle="--",color="gray",label="Nominal 90%")
    axes[1].set(xlabel="Gap minutes",ylabel="Whole-gap empirical coverage",title="Historical prediction intervals",ylim=(0,1));axes[1].legend()
    fig2.tight_layout();fig2.savefig(fig/"interval_coverage_and_gate.png",dpi=170);plt.close(fig2)
    # Example from test: authentic values masked only for reconstruction, never used in predictor.
    examples=adaptive[(adaptive.split=="test") & (adaptive.gap_minutes==180) & (adaptive.provider=="NOAA")]
    if len(examples):
        ex=examples.iloc[0];t=np.arange(int(ex.gap_samples));truth=json.loads(ex.truth_json); pred=json.loads(ex.prediction_json)
        plt.figure(figsize=(9,4));plt.plot(t,truth,".-",label="Held-out observed values");plt.plot(t,pred,"--",label="Reconstruction")
        plt.fill_between(t,np.array(pred)-ex.interval_halfwidth,np.array(pred)+ex.interval_halfwidth,alpha=.18,label="Calibrated prediction interval")
        plt.title("Retrospective masked NOAA gap | example only");plt.xlabel("Step in masked gap");plt.ylabel(f"Water level ({ex.unit}; datum preserved)");plt.legend();plt.tight_layout();plt.savefig(fig/"example_masked_gap.png",dpi=170);plt.close()


def run(root:Path):
    p=json.loads((root/"protocol.json").read_text())
    out=root/"results";out.mkdir(parents=True,exist_ok=True)
    df=load(root)
    profiles,series=series_profiles(df)
    cases=create_cases(series,p)
    assert set(cases.method)==set(METHODS)
    selected,training=choose_methods(cases)
    adv,q=calibrated_intervals(cases,selected,p)
    scores,overall,gate,sens=metrics(cases,adv,q,p)
    hashes=[]
    for fp in [root/"protocol.json",*(root/"data").glob("*.csv"),*(root/"source_archive").glob("*.zip")]:hashes.append(dict(relative_path=str(fp.relative_to(root)),sha256=sha(fp),bytes=fp.stat().st_size))
    to_csv={"data_manifest.csv":pd.DataFrame(hashes),"series_profiles.csv":profiles,"all_window_predictions.csv":cases,"training_model_scores.csv":training,"model_selection.csv":selected,"calibration_quantiles.csv":q,"adaptive_window_audit.csv":adv,"heldout_method_by_duration.csv":scores,"heldout_method_overall.csv":overall,"heldout_gate_summary.csv":gate,"gate_sensitivity.csv":sens}
    for name,table in to_csv.items():table.to_csv(out/name,index=False)
    plot_all(root,scores,gate,overall,series,adv)
    m={"n_original_observations":int(len(df)),"n_series":len(series),"n_source_files_archive_from_previous_phase":21,"n_train_windows":int(cases[cases.split=="train"].case_id.nunique()),"n_cal_windows":int(cases[cases.split=="cal"].case_id.nunique()),"n_test_windows":int(cases[cases.split=="test"].case_id.nunique()),"n_predictions_all_methods":int(len(cases)),"n_adaptive_test_windows":int((adv.split=="test").sum()),"nominal_interval_coverage":.9,"interval_caveat":"No time-series finite-sample coverage guarantee","result_kind":"retrospectively masked genuinely observed water levels; controlled gaps; no natural-gap truth"}
    (out/"run_summary.json").write_text(json.dumps(m,indent=2)+"\n")
    print("Run summary:",json.dumps(m,indent=2)); print("\nOverall:\n",overall.to_string(index=False));print("\nGate:\n",gate.to_string(index=False));print("\nSelections:\n",selected.groupby("chosen_method").size().to_string())
    return m

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1]);args=parser.parse_args()
    run(args.root)
