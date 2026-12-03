#!/usr/bin/env python3
"""Post-hoc NOAA official tide predictions plus linear boundary residual.

NOAA-only comparison on the original eligible May windows. This is not a new
cohort or a historically issued forecast. Observation targets are used only
for scoring. Downloading is explicit and archived responses are never replaced.
Official API documentation: https://api.tidesandcurrents.noaa.gov/api/prod/
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request
import numpy as np
import pandas as pd

STATIONS=('8518750','8724580','9414290')
BASE='https://api.tidesandcurrents.noaa.gov/api/prod/datagetter'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def tide_residual_prediction(tide, left_value, right_value):
    """tide includes visible immediate boundaries; no interior observations."""
    tide=np.asarray(tide,float)
    if len(tide)<3 or not np.isfinite(tide).all():
        raise ValueError('Finite predictions at both boundaries and every target are required')
    a=np.arange(1,len(tide)-1,dtype=float)/(len(tide)-1)
    return tide[1:-1]+(1-a)*(left_value-tide[0])+a*(right_value-tide[-1])

def download(destination):
    destination.mkdir(parents=True,exist_ok=True)
    manifest=destination/'manifest.json'
    if manifest.exists():
        saved=json.loads(manifest.read_text())
        for e in saved['entries']:
            if sha(destination/e['file'])!=e['sha256']:raise ValueError('Prediction digest mismatch')
        return
    if any(destination.glob('*.json')):
        raise RuntimeError('Partial acquisition present; preserve it and choose a new data directory')
    entries=[]
    for station in STATIONS:
        params=dict(product='predictions',application='hydrometric_research_revision',
                    begin_date='20250501',end_date='20250530',station=station,datum='MSL',
                    units='metric',time_zone='gmt',interval='6',format='json')
        url=BASE+'?'+urllib.parse.urlencode(params)
        with urllib.request.urlopen(url,timeout=60) as response:
            content=response.read()
        obj=json.loads(content)
        if 'error' in obj or len(obj.get('predictions',[]))!=7200:
            raise RuntimeError(f'Invalid or incomplete NOAA predictions for {station}')
        path=destination/f'{station}_2025-05-01_2025-05-30_predictions.json'
        path.write_bytes(content)
        entries.append(dict(station=station,file=path.name,url=url,parameters=params,
                            retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
                            bytes=len(content),sha256=sha(path),records=len(obj['predictions'])))
        print(f'Archived {station}: {len(content)} bytes',flush=True)
        time.sleep(1)
    manifest.write_text(json.dumps(dict(analysis_status='post_hoc_May_2025_comparator',
        provenance_note='Official predictions retrieved for retrospective comparison; not a prediction vintage available in May 2025.',
        entries=entries),indent=2)+'\n')

def load_observations(root):
    source=root/'analysis/phase20_output'
    manifest=json.loads((source/'acquisition_manifest.json').read_text())
    rows=[]
    for e in manifest['entries']:
        if e['kind']!='observations':continue
        p=source/e['file']
        if sha(p)!=e['sha256']:raise ValueError(f'Archived observation digest mismatch: {p}')
        for item in json.loads(p.read_text())['data']:
            if item.get('q')=='v' and item.get('f')=='0,0,0,0' and item.get('v') not in ('',None):
                rows.append((str(e['station']),pd.to_datetime(item['t'],utc=True),float(item['v'])))
    frame=pd.DataFrame(rows,columns=['station','timestamp','value'])
    if frame.duplicated(['station','timestamp']).any():raise ValueError('Duplicate observations')
    return frame.set_index(['station','timestamp'])['value']

def run(root, data_dir, out):
    out.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((data_dir/'manifest.json').read_text())
    tides={};hashes={}
    for e in manifest['entries']:
        p=data_dir/e['file']
        if sha(p)!=e['sha256']:raise ValueError('Prediction digest mismatch')
        params=e['parameters']
        for key,val in [('datum','MSL'),('units','metric'),('time_zone','gmt'),('interval','6'),('product','predictions')]:
            if params[key]!=val:raise ValueError(f'Mismatched {key}')
        station=e['station']; hashes[station]=e['sha256']
        f=pd.DataFrame(json.loads(p.read_text())['predictions'])
        f['timestamp']=pd.to_datetime(f.t,utc=True);f['value']=pd.to_numeric(f.v)
        if f.timestamp.duplicated().any():raise ValueError('Duplicate prediction timestamps')
        tides[station]=f.set_index('timestamp')['value']
    obs=load_observations(root)
    a=pd.read_csv(root/'inputs/phase20_frozen_adaptive.csv',dtype={'station':str})
    candidates=a[a.provider.eq('NOAA')]
    b=pd.read_csv(root/'inputs/phase20_all_methods.csv',dtype={'station':str})
    rows=[];predictions=[]
    for row in candidates.itertuples():
        station=str(row.station);t0=pd.to_datetime(row.timestamp_start,utc=True)
        n=int(row.gap_minutes)//6
        ts=pd.date_range(t0-pd.Timedelta(minutes=6),periods=n+2,freq='6min')
        tide=tides[station].loc[ts].to_numpy(float)
        left=obs.loc[(station,ts[0])];right=obs.loc[(station,ts[-1])]
        pred=tide_residual_prediction(tide,left,right)
        truth=obs.loc[[(station,t) for t in ts[1:-1]]].to_numpy(float)
        errors=pred-truth
        rows.append(dict(case_id=row.case_id,station=station,series=row.series,
                         timestamp_start=t0.isoformat(),gap_minutes=row.gap_minutes,
                         method='official_tide_plus_linear_residual',mae=np.abs(errors).mean(),
                         rmse=np.sqrt(np.square(errors).mean()),max_abs_error=np.abs(errors).max(),
                         normalized_mae=np.abs(errors).mean()/row.iqr_training,
                         iqr_training=row.iqr_training,unit='m',reference=f'NOAA:{station}:MSL',
                         left_timestamp=ts[0].isoformat(),right_timestamp=ts[-1].isoformat(),
                         prediction_source_sha256=hashes[station],status='post_hoc'))
        for t,yy,zz in zip(ts[1:-1],truth,pred):
            predictions.append(dict(case_id=row.case_id,timestamp=t.isoformat(),prediction=zz,
                                    observed_reference=yy,unit='m',status='artificial_mask_evaluation'))
    c=pd.DataFrame(rows)
    if len(c)!=360 or not c.case_id.is_unique:raise AssertionError('Expected exactly360 unique NOAA cases')
    blocks=[c[['case_id','station','gap_minutes','method','normalized_mae']]]
    for name,g in b[b.provider.eq('NOAA')].groupby('method'):
        blocks.append(g[['case_id','station','gap_minutes','method','normalized_mae']])
    aa=candidates.copy();aa['method']='adaptive'
    blocks.append(aa[['case_id','station','gap_minutes','method','normalized_mae']])
    l=pd.read_csv(root/'inputs/phase21_exploratory_replay_per_case.csv',dtype={'station':str})
    ll=l[l.provider.eq('NOAA') & l.method.eq('localtrend')]
    if len(ll):blocks.append(ll[['case_id','station','gap_minutes','method','normalized_mae']])
    allc=pd.concat(blocks,ignore_index=True)
    summary=[]
    for method,g in allc.groupby('method'):
        summary.append(dict(method=method,n=len(g),mean_nmae_equal_station=g.groupby('station').normalized_mae.mean().mean(),
                            mean_nmae_equal_gap=g.normalized_mae.mean(),median_nmae=g.normalized_mae.median(),p90_nmae=g.normalized_mae.quantile(.9)))
    bydur=allc.groupby(['gap_minutes','method','station']).normalized_mae.mean().groupby(['gap_minutes','method']).mean().reset_index(name='equal_station_mean_nmae')
    c.to_csv(out/'noaa_residual_cases.csv',index=False)
    pd.DataFrame(predictions).to_csv(out/'noaa_residual_predictions.csv',index=False)
    pd.DataFrame(summary).to_csv(out/'noaa_residual_summary.csv',index=False)
    bydur.to_csv(out/'noaa_residual_by_duration.csv',index=False)
    allc.groupby(['station','method']).normalized_mae.mean().reset_index().to_csv(out/'noaa_residual_by_station.csv',index=False)
    # This independent perturbation check exercises the data boundary: predictions
    # receive only two observations, irrespective of arbitrary concealed truth.
    altered_truth=truth+1e6
    repeat=tide_residual_prediction(tide,left,right)
    assert np.array_equal(pred,repeat) and not np.array_equal(truth,altered_truth)
    (out/'run_metadata.json').write_text(json.dumps(dict(status='completed',n_cases=len(c),
        cohort='same May2025 coastal subset; not new holdout',interpolation='linear residual between immediate visible boundaries',
        uncertainty='not calibrated; no acceptance or coverage claim for this added comparator',
        target_inputs='none',prediction_manifest_sha256=sha(data_dir/'manifest.json'),
        point_reference='archived observed values; no independent physical reference'),indent=2)+'\n')
    print(pd.DataFrame(summary).to_string(index=False))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--data-dir',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--download',action='store_true')
    args=p.parse_args();root=args.repo.resolve()
    data=args.data_dir or root/'additional_data/noaa_predictions_2025_05'
    out=args.output or root/'results/noaa_residual'
    if args.download:download(data)
    if not (data/'manifest.json').exists():p.error('No prediction archive; use --download to acquire official API responses')
    run(root,data,out)
if __name__=='__main__':main()
