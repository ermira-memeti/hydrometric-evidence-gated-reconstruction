#!/usr/bin/env python3
"""Independent exploratory replay of Phase 21-style method-specific empirical calibration.

Uses archived Phase 19 Sep 2024 data and the frozen Phase 19 sampling/quantile rules,
then tests on frozen May 2025 cases. Outputs are a scientific reconstruction attempt,
NOT a claim of bitwise equivalence with missing original Phase 21 code.
"""
import hashlib
import importlib.util
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import diags
from scipy.sparse.linalg import splu
from functools import lru_cache

HOME = Path(__file__).resolve().parent
FROZEN = HOME/'phase20_output'/'frozen_inputs'
SOURCE19 = HOME/'P4_19_results_to_upload.zip'
SOURCE20 = HOME/'phase20_output'
OUT = HOME/'verified_results'
OUT.mkdir(exist_ok=True)


def import_frozen():
    ss = importlib.util.spec_from_file_location('phase18_reconstruction',FROZEN/'phase18_frozen_reconstruction_source.py')
    x=importlib.util.module_from_spec(ss);sys.modules['phase18_reconstruction']=x;ss.loader.exec_module(x)
    ps=importlib.util.spec_from_file_location('phase19_evaluation',FROZEN/'phase19_frozen_evaluation_source.py')
    m=importlib.util.module_from_spec(ps);ps.loader.exec_module(m)
    return x,m


def ingest_historical_2024():
    with zipfile.ZipFile(SOURCE19) as z:
        manifest=json.loads(z.read('phase19_output/acquisition_manifest.json'))
        checks=pd.read_csv(io.BytesIO(z.read('phase19_output/file_checksums.csv'))).set_index('file')
        assert manifest['status']=='COMPLETE' and not manifest['errors'] and len(manifest['entries'])==33
        audit=[];rows=[]
        for e in manifest['entries']:
            raw=z.read('phase19_output/'+e['file'])
            h=hashlib.sha256(raw).hexdigest()
            ok=h==e['sha256']==checks.at[e['file'],'sha256'] and len(raw)==int(e['bytes'])==int(checks.at[e['file'],'bytes'])
            if not ok:raise RuntimeError('Invalid Phase 19 source '+e['file'])
            if e['provider'] not in ('NOAA','USGS') or e['kind'] not in ('observations','continuous'):continue
            audit.append(e['file'])
            d=json.loads(raw)
            if e['kind']=='observations':
                for i,v in enumerate(d['data']):
                    if v.get('v') in (None,''):continue
                    t=pd.to_datetime(v['t'],utc=True)
                    rows.append({'series':f"NOAA|{e['station']}",'provider':'NOAA','station':e['station'],
                        'timestamp':t,'value':float(v['v']),'unit':'m',
                        'reference':f"NOAA:{e['station']}:MSL",'record_id':f"NOAA:{e['station']}:{t.isoformat()}",
                        'source_sha':h,'source_file':e['file'],'source_url':e['url']})
            else:
                for i,f in enumerate(d['features']):
                    v=f['properties'];t=pd.to_datetime(v['time'],utc=True)
                    if v['parameter_code']!='00065' or v['monitoring_location_id']!=e['station']:raise ValueError('Wrong parameter')
                    rows.append({'series':f"USGS|{e['station']}|{v['time_series_id']}",
                        'provider':'USGS','station':e['station'],'timestamp':t,'value':float(v['value']),
                        'unit':'ft','reference':f"USGS:{e['station']}:LOCAL_GAGE_ZERO",
                        'record_id':f['id'],'source_sha':h,'source_file':e['file'],'source_url':e['url']})
    df=pd.DataFrame(rows).sort_values(['series','timestamp']).reset_index(drop=True)
    assert len(df)==25531, f"Unexpected historical NOAA/USGS records {len(df)}"  # Phase 19 MAIN records
    assert not df.duplicated(['series','timestamp']).any()
    return df, audit


@lru_cache(maxsize=256)
def _localtrend_solver(n, a, b, lam):
    # Same penalized second-difference objective as the uncached solver.
    # Cache is only computational: model weights/penalty never change.
    weights=np.ones(n)
    weights[a:b]=0
    D=diags([np.ones(n-2),-2*np.ones(n-2),np.ones(n-2)],
            [0,1,2],shape=(n-2,n),format='csc')
    H=diags(weights,0,format='csc') + lam*(D.T@D)
    return weights,splu(H.tocsc())


def localtrend(y,seg,start,length,lam=20.0,ctx=48):
    stop=start+length
    region=seg[start]
    l=start-1
    while l>0 and seg[l-1]==region and start-l<ctx:l-=1
    r=stop
    while r<len(y)-1 and seg[r+1]==region and r-stop+1<ctx:r+=1
    # Targets are omitted from the observation-fit component; only adjacent
    # observed boundary/context records contribute to the fitted trajectory.
    values=np.asarray(y[l:r+1],float)
    n=len(values)
    if n < 4:raise ValueError('Insufficient local points')
    a=start-l;b=stop-l
    weights,solver=_localtrend_solver(n,a,b,float(lam))
    pred=solver.solve(weights*values)
    return np.asarray(pred[a:b],float)


def make_calibration_2024(df, frozen18, frozen19, frozen_q, chosen, iqr_lookup):
    cal=[];all_select=[]
    for series,g in df.groupby('series',sort=True):
        prov=g.provider.iloc[0];assert prov in ('NOAA','USGS')
        step=6 if prov=='NOAA' else 15
        calpart = g[(g.timestamp>=pd.Timestamp('2024-09-08T00:00Z')) &
                    (g.timestamp<=pd.Timestamp('2024-09-14T23:59:59Z'))].copy().reset_index(drop=True)
        if calpart.empty:raise ValueError('Missing 2024 calibration data '+series)
        y=calpart.value.to_numpy(float)
        seg=(calpart.timestamp.diff().dt.total_seconds().div(60).isna() |
             calpart.timestamp.diff().dt.total_seconds().div(60).ne(step)).cumsum().to_numpy()
        for duration in (30,60,180,360):
            length=duration//step
            dig=hashlib.sha256(f'{series}|cal|{duration}|{frozen19.SEED}'.encode()).digest()
            rng=np.random.default_rng(int.from_bytes(dig[:8],'big'))
            starts=frozen19._positions(seg,length,18,rng)
            iqr=iqr_lookup[series]
            errors={}
            for j,start in enumerate(starts):
                truth=y[start:start+length].copy()
                ls=frozen18.scale_from_visible(y,start,length,iqr)
                assert seg[start-4]==seg[start+length+3]
                for method in ('pchip','localtrend',chosen[(series,duration)]):
                    if method=='localtrend':pred=localtrend(y,seg,start,length)
                    else:pred=frozen18.predict(y,seg,start,length,step,method,bounds=(0,len(y)))
                    key=(series,duration,method)
                    cal.append({'series':series,'gap_minutes':duration,'window_no':j,'method':method,
                        'scaled_max_residual':float(np.max(np.abs(pred-truth))/ls),
                        'normalized_mae':float(np.mean(np.abs(pred-truth))/iqr),
                        'timestamp':calpart.timestamp.iloc[start].isoformat()})
    cal=pd.DataFrame(cal).drop_duplicates(['series','gap_minutes','window_no','method'])
    quant=[];comparisons=[]
    for (series,duration,method),g in cal.groupby(['series','gap_minutes','method']):
        q = frozen19.q_conformal(g.scaled_max_residual)
        quant.append({'series':series,'gap_minutes':duration,'method':method,
                      'n_calibration':len(g),'q':q})
        if method==chosen[(series,duration)]:
            expected=float(frozen_q[(series,duration)])
            comparisons.append({'series':series,'gap_minutes':duration,'method':method,
                                'calculated_q':q,'frozen_q':expected,'abs_diff':abs(q-expected)})
    qt=pd.DataFrame(quant)
    compare=pd.DataFrame(comparisons)
    if not (compare.abs_diff < 1e-7).all():
        print('NOTICE: FROZEN QUANTILE REPLAY MISMATCHES',compare[compare.abs_diff>=1e-7].to_string(index=False))
    return cal,qt,compare


def get_phase20_records():
    man=json.loads((SOURCE20/'acquisition_manifest.json').read_text())
    data=[]
    for e in man['entries']:
        if e['kind'] not in ('observations','continuous'):continue
        d=json.loads((SOURCE20/e['file']).read_text())
        if e['kind']=='observations':
            for v in d['data']:
                if v.get('q')!='v' or v.get('f')!='0,0,0,0' or v.get('v') in ('',None):continue
                data.append({'series':f"NOAA|{e['station']}",'timestamp':pd.to_datetime(v['t'],utc=True),'value':float(v['v'])})
        else:
            for f in d['features']:
                v=f['properties']
                if v['approval_status']!='Approved':continue
                data.append({'series':f"USGS|{e['station']}|{v['time_series_id']}",'timestamp':pd.to_datetime(v['time'],utc=True),'value':float(v['value'])})
    out=pd.DataFrame(data).sort_values(['series','timestamp']).reset_index(drop=True)
    assert len(out)==27241
    return out


def eval_phase21_method_specific(df,qt, adaptive):
    qlookup={(r.series,int(r.gap_minutes),r.method):r.q for r in qt.itertuples()}
    caseids=set(adaptive.case_id)
    store=[]
    for series,g in df.groupby('series',sort=True):
        g=g.reset_index(drop=True)
        yy=g.value.to_numpy(float)
        tt=dict(zip(g.timestamp,range(len(g))))
        step=6 if series.startswith('NOAA') else 15
        seg=(g.timestamp.diff().dt.total_seconds().div(60).isna() | g.timestamp.diff().dt.total_seconds().div(60).ne(step)).cumsum().to_numpy()
        rows=adaptive[adaptive.series==series].sort_values(['gap_minutes','timestamp_start'])
        for r in rows.itertuples():
            start=tt[pd.Timestamp(r.timestamp_start)]
            stop=start+int(r.gap_samples)
            truth=yy[start:stop]
            assert len(truth)==r.gap_samples
            for method in ('pchip','localtrend'):
                if method=='pchip':pred=frozen18.predict(yy,seg,start,len(truth),step,'pchip',bounds=(0,len(yy)))
                else:pred=localtrend(yy,seg,start,len(truth))
                err=np.abs(pred-truth);half=qlookup[(series,int(r.gap_minutes),method)]*r.visible_scale
                store.append({'case_id':r.case_id,'series':series,'station':r.station,'provider':r.provider,
                     'gap_minutes':r.gap_minutes,'method':method,'normalized_mae':float(err.mean()/r.iqr_training),
                     'max_abs_error':float(err.max()),'interval_halfwidth':half,
                     'normalized_halfwidth':float(half/r.iqr_training),
                     'whole_gap_covered':bool(err.max() <= half+1e-12),
                     'accepted':bool(half/r.iqr_training <= 0.15),
                     'over_tolerance':bool(err.max() > (0.05 if r.provider=='NOAA' else 0.1))})
    return pd.DataFrame(store)


if __name__=='__main__':
    frozen18,frozen19=import_frozen()
    base=pd.read_csv(OUT/'phase20_frozen_adaptive.csv')
    selected=pd.read_csv(FROZEN/'phase18_model_selection.csv')
    frozen_q_table=pd.read_csv(FROZEN/'phase19_interval_quantiles.csv')
    chosen={(r.series,int(r.gap_minutes)):r.chosen_method for r in selected.itertuples()}
    frozen_q={(r.series,int(r.gap_minutes)):r.q_phase19_station for r in frozen_q_table.itertuples()}
    profiles=pd.read_csv(FROZEN/'phase18_series_profiles.csv')
    iqrs={r.series:r.training_iqr for r in profiles.itertuples()}
    past,historyfiles=ingest_historical_2024()
    print('P19 historical observed',len(past),'raw files',len(historyfiles))
    cal,qt,compare=make_calibration_2024(past,frozen18,frozen19,frozen_q,chosen,iqrs)
    cal.to_csv(OUT/'phase21_reconstructed_calibration_cases.csv',index=False)
    qt.to_csv(OUT/'phase21_reconstructed_calibration_quantiles.csv',index=False)
    compare.to_csv(OUT/'phase19_frozen_quantile_replay_checks.csv',index=False)
    print('FROZEN QUANTILE CHECKS', len(compare), 'max_error',compare.abs_diff.max())
    if compare.abs_diff.max()>1e-7: raise RuntimeError('Frozen quantile does not replay exactly')
    may=get_phase20_records()
    eval=eval_phase21_method_specific(may,qt,base)
    eval.to_csv(OUT/'phase21_exploratory_replay_per_case.csv',index=False)
    print(eval.groupby('method').agg(n=('case_id','size'),nmae=('normalized_mae','mean'),coverage=('whole_gap_covered','mean'),accepted=('accepted','sum')).to_string())
    for meth,g in eval.groupby('method'):
        good=g[g.accepted]
        print('METHOD',meth,'accepted',len(good),'accepted_over_tol',int(good.over_tolerance.sum()),
              'mean norm interval width',np.mean(g.normalized_halfwidth*2))
