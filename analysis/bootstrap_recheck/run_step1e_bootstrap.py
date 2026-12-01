#!/usr/bin/env python3
"""P4 Step 1E: descriptive five-day block bootstrap of existing May 2025 results.

This analysis does not refit, tune, or change the May 2025 models. It uses
previously verified case-level scores only and is exploratory/descriptive.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
INPUT=HERE/'inputs'
OUT=HERE/'results'
OUT.mkdir(exist_ok=True)
SEED=20261109
REPS=2000

base=pd.read_csv(INPUT/'phase20_frozen_adaptive.csv')
expl=pd.read_csv(INPUT/'phase21_exploratory_replay_per_case.csv')
assert base.case_id.nunique()==576 and len(base)==576
assert len(expl)==1152 and expl.groupby('method').size().to_dict()=={'localtrend':576,'pchip':576}
wide=expl.pivot(index='case_id',columns='method',values='normalized_mae').reset_index()
w=base[['case_id','station','series','provider','gap_minutes','timestamp_start','normalized_mae','covered_whole_gap','accepted_primary_gate']].merge(wide,on='case_id',validate='1:1')
w=w.rename(columns={'normalized_mae':'adaptive','pchip':'pchip','localtrend':'localtrend'})
w['day']=pd.to_datetime(w.timestamp_start,utc=True).dt.day
w['block5']=(w.day-1)//5
assert w.block5.nunique()==6 and w.station.nunique()==5
assert not w[['adaptive','pchip','localtrend']].isna().any().any()

# Primary paired analysis: preserve the 6 contiguous 5-day blocks per
# station, resample six blocks independently within each station, weight
# stations equally. Each sampled block includes all eligible gap durations.
fields=['adaptive','pchip','localtrend','covered_whole_gap','accepted_primary_gate']
groups={s:[g.loc[g.block5.eq(k),fields].to_numpy(float) for k in range(6)] for s,g in w.groupby('station')}
assert all(len(x)==6 for x in groups.values())
assert all(sum(len(b) for b in blocks)>=96 for blocks in groups.values())

rng=np.random.default_rng(SEED)
reps=[]
for j in range(REPS):
    perstation=[]
    for station,blocks in sorted(groups.items()):
        pick=rng.integers(0,6,size=6)
        arr=np.vstack([blocks[p] for p in pick])
        perstation.append(arr.mean(axis=0))
    means=np.mean(perstation,axis=0)
    rec={'replicate':j,'adaptive':means[0],'pchip':means[1],'localtrend':means[2],
         'adaptive_minus_pchip':means[0]-means[1],
         'adaptive_minus_localtrend':means[0]-means[2],
         'adaptive_coverage':means[3], 'adaptive_acceptance':means[4]}
    reps.append(rec)
r=pd.DataFrame(reps)
# Observed equal-station point estimates (not equal-window weighted)
gm=w.groupby('station')[fields].mean(numeric_only=True).mean(axis=0)
obs={'adaptive':float(gm['adaptive']),'pchip':float(gm['pchip']),'localtrend':float(gm['localtrend']),
     'adaptive_minus_pchip':float(gm['adaptive']-gm['pchip']),
     'adaptive_minus_localtrend':float(gm['adaptive']-gm['localtrend']),
     'adaptive_coverage':float(gm['covered_whole_gap']),
     'adaptive_acceptance':float(gm['accepted_primary_gate'])}
rows=[]
for metric,val in obs.items():
    x=r[metric].to_numpy()
    rows.append({'metric':metric,'observed_equal_station':val,'bootstrap_2_5':np.quantile(x,.025),
                 'bootstrap_97_5':np.quantile(x,.975),'replicates':REPS,'seed':SEED,
                 'resampling_unit':'5-day contiguous blocks within station',
                 'station_weights':'equal','n_stations':5,'n_blocks_per_station':6})
results=pd.DataFrame(rows)
results.to_csv(OUT/'bootstrap_summary.csv',index=False)
r.to_csv(OUT/'bootstrap_replicates.csv',index=False)
w[['case_id','station','day','block5','gap_minutes','adaptive','pchip','localtrend','covered_whole_gap','accepted_primary_gate']].to_csv(OUT/'paired_case_metrics.csv',index=False)

# An alternative paired calendar-block bootstrap resamples the six shared
# calendar blocks across stations, preserving common date shocks. A sensitivity
# check, not a superiority proof or a second confirmatory analysis.
rg=np.random.default_rng(SEED)
calblocks=[w.loc[w.block5.eq(k),['station']+fields].copy() for k in range(6)]
a=[]
for j in range(REPS):
    pick=rg.integers(0,6,size=6)
    resamp=pd.concat([calblocks[p] for p in pick],ignore_index=True)
    me=resamp[fields].mean(numeric_only=True)
    a.append({'replicate':j,'adaptive_minus_pchip':float(me['adaptive']-me['pchip']),
              'adaptive_minus_localtrend':float(me['adaptive']-me['localtrend']),
              'adaptive_coverage':float(me['covered_whole_gap']),
              'adaptive_acceptance':float(me['accepted_primary_gate'])})
c=pd.DataFrame(a)
c.to_csv(OUT/'calendar_block_bootstrap_replicates.csv',index=False)
cs=[]
point=w[fields].mean(numeric_only=True)
for m in ['adaptive_minus_pchip','adaptive_minus_localtrend','adaptive_coverage','adaptive_acceptance']:
    if m=='adaptive_minus_pchip':v=point['adaptive']-point['pchip']
    elif m=='adaptive_minus_localtrend':v=point['adaptive']-point['localtrend']
    elif m=='adaptive_coverage':v=point['covered_whole_gap']
    else:v=point['accepted_primary_gate']
    cs.append({'metric':m,'observed_pooled_windows':v,'bootstrap_2_5':c[m].quantile(.025),
               'bootstrap_97_5':c[m].quantile(.975),'replicates':REPS,'seed':SEED,
               'resampling_unit':'5-day shared UTC calendar blocks','station_weights':'eligible-window weighted'})
pd.DataFrame(cs).to_csv(OUT/'calendar_block_sensitivity_summary.csv',index=False)

# QA
assert len(r)==len(c)==REPS
assert all(results.bootstrap_2_5 < results.bootstrap_97_5)
assert abs(float(w.adaptive.mean())-.062346803031)<1e-9
assert abs(float(w.localtrend.mean())-.057096921440)<1e-9
assert abs(float(w.pchip.mean())-.086378949779)<1e-9
print('DATA', len(w),'STATIONS',len(groups),'BLOCKS',6,'REPLICATES',REPS)
print('EQUAL STATION BOOTSTRAP\n',results.to_string(index=False))
print('CALENDAR BLOCK SENSITIVITY\n',pd.DataFrame(cs).to_string(index=False))
(OUT/'run_metadata.json').write_text(json.dumps({'seed':SEED,'replicates':REPS,'n_cases':len(w),
    'primary':'5-day blocks resampled independently within 5 stations, equal station weighting',
    'secondary':'6 shared UTC five-day blocks, pooled eligible-window weighting',
    'interpretation':'descriptive, post-hoc computational uncertainty; not population generalization'},indent=2)+'\n')
