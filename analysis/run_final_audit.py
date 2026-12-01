#!/usr/bin/env python3
"""Paper 4 final arithmetic audit from preserved case-level Phase20/21 and Phase22 outputs.
This is a descriptive reconciliation audit, not fresh independent test season or physical-truth verification.
"""
import os, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
INP=ROOT/'inputs'; OUT=ROOT/'analysis'; FIG=ROOT/'figures'
OUT.mkdir(exist_ok=True);FIG.mkdir(exist_ok=True)
original=pd.read_csv(INP/'phase20_all_methods.csv')
adaptive=pd.read_csv(INP/'phase20_frozen_adaptive.csv')
phase21=pd.read_csv(INP/'phase21_exploratory_replay_per_case.csv')
phase22=pd.read_csv(INP/'phase22_case_level_decisions.csv')
phase22cohort=pd.read_csv(INP/'phase22_comparison_by_cohort.csv')
shifted=pd.read_csv(INP/'shifted_comparison_summary.csv')
bootstrap=pd.read_csv(INP/'bootstrap_summary.csv')
assert len(adaptive)==576 and adaptive.case_id.is_unique
assert adaptive.station.nunique()==5 and set(adaptive.gap_minutes.unique())=={30,60,180,360}
assert len(original)==576*4 and set(original.method.unique())=={'persistence','linear','pchip','harmonic'}
assert len(phase21)==576*2 and set(phase21.method.unique())=={'pchip','localtrend'}
assert not phase21.duplicated(['case_id','method']).any()
assert len(phase22)==35*4 and phase22.task_id.nunique()==35
assert phase22cohort.tasks.sum()==140

primary=pd.DataFrame({'case_id':adaptive.case_id,'station':adaptive.station,'provider':adaptive.provider,
                      'gap_minutes':adaptive.gap_minutes,'date':pd.to_datetime(adaptive.timestamp_start).dt.date,
                      'adaptive':adaptive.normalized_mae,'accepted':adaptive.accepted_primary_gate.astype(bool),
                      'covered':adaptive.covered_whole_gap.astype(bool),'max_abs':adaptive.max_abs_error,
                      'normalized_halfwidth':adaptive.normalized_halfwidth,'iqr_training':adaptive.iqr_training,
                      'unit':adaptive.unit})
for method in ['persistence','linear','pchip','harmonic']:
 d=original[original.method.eq(method)][['case_id','normalized_mae','rmse']].rename(columns={'normalized_mae':method,'rmse':method+'_rmse'})
 primary=primary.merge(d,on='case_id',validate='one_to_one')
lt=phase21.loc[phase21.method.eq('localtrend'),['case_id','normalized_mae']].rename(columns={'normalized_mae':'localtrend'})
primary=primary.merge(lt,on='case_id',validate='one_to_one')
assert primary.notna().all().all()

# Reproduce aggregate findings independent of previously written summaries.
method_order=['persistence','linear','pchip','harmonic','adaptive','localtrend']
means=primary[method_order].mean().to_dict()
rel=(means['pchip']-means['adaptive'])/means['pchip']
thresholds=np.where(primary.provider.eq('NOAA'),0.05,0.10)
thresholds_hi=2*thresholds
primary['over_tol']=primary.max_abs.to_numpy()>thresholds
primary['over_tol_hi']=primary.max_abs.to_numpy()>thresholds_hi

station=primary.groupby('station').agg(n=('case_id','size'),adaptive_nmae=('adaptive','mean'),pchip_nmae=('pchip','mean'),localtrend_nmae=('localtrend','mean'),covered=('covered','sum'),accepted=('accepted','sum'),over_primary_accepted=('over_tol',lambda x:int((x & primary.loc[x.index,'accepted']).sum()))).reset_index()
station['adaptive_better_than_pchip']=station.adaptive_nmae<station.pchip_nmae
station['accepted_pct']=station.accepted/station.n*100
station['risk_at_tol']=station.over_primary_accepted/station.accepted.replace(0,np.nan)*100
station.to_csv(OUT/'station_metrics_verified.csv',index=False,float_format='%.10g')

durations=primary.groupby('gap_minutes').agg(n=('case_id','size'),adaptive_nmae=('adaptive','mean'),pchip_nmae=('pchip','mean'),localtrend_nmae=('localtrend','mean'),covered=('covered','sum'),accepted=('accepted','sum'),over_tol_accept=('over_tol',lambda x:int((x & primary.loc[x.index,'accepted']).sum())),over_tol_hi_accept=('over_tol_hi',lambda x:int((x & primary.loc[x.index,'accepted']).sum()))).reset_index()
durations['accept_pct']=durations.accepted/durations.n*100
durations.to_csv(OUT/'duration_metrics_verified.csv',index=False,float_format='%.10g')

acc=primary[primary.accepted];rej=primary[~primary.accepted]
by_gate={
 'scheduled_windows':600,'eligible_windows':len(primary), 'excluded_windows':24,
 'source_series':5, 'covered_windows':int(primary.covered.sum()),
 'whole_gap_coverage_pct':float(100*primary.covered.mean()),
 'accepted_windows':len(acc), 'accepted_rate_pct':float(100*len(acc)/len(primary)),
 'abstentions':len(rej), 'accepted_over_primary_tolerance':int(acc.over_tol.sum()),
 'accepted_over_secondary_tolerance':int(acc.over_tol_hi.sum()),
 'accepted_over_primary_tolerance_pct':float(100*acc.over_tol.mean()),
 'accepted_nmae_mean':float(acc.adaptive.mean()),
 'rejected_nmae_mean':float(rej.adaptive.mean()),
 'method_nmae_pooled':{k:float(v) for k,v in means.items()},
 'relative_adaptive_vs_pchip_pct':float(rel*100),
 'stations_adaptive_better_pchip':int(station.adaptive_better_than_pchip.sum()),
 'stations_accepted_ge_20pct':int((station.accepted_pct>=20).sum()),
 'stations_ge_20pct_and_accepted_risk_le_10pct':int(((station.accepted_pct>=20)&(station.risk_at_tol<=10)).sum()),
 'phase22_tasks':35,'phase22_decisions':len(phase22),
 'shifted_eligible':int(shifted.shifted_eligible.iloc[0]),
 'bootstrap_replicates':int(bootstrap.replicates.iloc[0]),
 'bootstrap_seed':int(bootstrap.seed.iloc[0]),
}
assert abs(means['adaptive']-0.0623468030313)<1e-8
assert abs(means['pchip']-0.086378949779)<1e-8
assert int(primary.covered.sum())==541
assert len(acc)==258 and int(acc.over_tol.sum())==10
assert by_gate['shifted_eligible']==566 and by_gate['bootstrap_replicates']==2000

cal=[]
for m in ['pchip','localtrend']:
 d=phase21[phase21.method.eq(m)]
 cal.append({'method':m,'n':len(d),'nmae':d.normalized_mae.mean(),'coverage':int(d.whole_gap_covered.sum()),'accepted':int(d.accepted.sum()),'accept_over_tol':int((d.accepted & d.over_tolerance).sum()),'mean_normalized_fullwidth':float((d.normalized_halfwidth*2).mean())})
cal.append({'method':'adaptive','n':len(primary),'nmae':means['adaptive'],'coverage':int(primary.covered.sum()),'accepted':len(acc),'accept_over_tol':int(acc.over_tol.sum()),'mean_normalized_fullwidth':float((2*primary.normalized_halfwidth).mean())})
caldf=pd.DataFrame(cal).set_index('method').loc[['adaptive','pchip','localtrend']].reset_index()
caldf.to_csv(OUT/'calibration_method_metrics_verified.csv',index=False,float_format='%.10g')

# Equal-retention analysis is exploratory. Rank each method by its own historical-calibrated halfwidth (not May error).
rc=[]
for method in ['adaptive','pchip','localtrend']:
 if method=='adaptive':
  d=primary[['case_id','max_abs','iqr_training','normalized_halfwidth']].copy()
 else:
  d=phase21[phase21.method.eq(method)].merge(adaptive[['case_id','iqr_training']],on='case_id',validate='one_to_one')[['case_id','max_abs_error','iqr_training','normalized_halfwidth']].rename(columns={'max_abs_error':'max_abs'})
  # For method-specific max_abs_error from phase21.
 d['norm_max_error']=d.max_abs/d.iqr_training
 d=d.sort_values(['normalized_halfwidth','case_id']).reset_index(drop=True)
 for keep in [0.1,0.2,0.3,0.4,0.5,0.6,0.8,1.0]:
  n=int(round(len(d)*keep)); sub=d.head(n)
  rc.append({'method':method,'retention_target':keep,'retained_n':n,'mean_normalized_max_error':float(sub.norm_max_error.mean()),'mean_calibrated_normalized_halfwidth':float(sub.normalized_halfwidth.mean())})
pd.DataFrame(rc).to_csv(OUT/'exploratory_equal_retention_risk.csv',index=False,float_format='%.10g')

# Reconcile Phase22 policy outcomes independently of scoring claims; no physical accuracy measures.
gate_summary=[]
for gate,grp in phase22.groupby('gate'):
 gate_summary.append({'gate':gate,'total_tasks':len(grp),'documentary_tasks':sum(grp.task_id.str.startswith('D')),'synthetic_tasks':sum(grp.task_id.str.startswith('SYN')),'positive_tasks':sum(grp.task_id.str.startswith('P')),'unconditional_accepts':sum(grp.decision=='ACCEPT')})
pd.DataFrame(gate_summary).to_csv(OUT/'phase22_gate_counts_verified.csv',index=False)
phase22cohort.to_csv(OUT/'phase22_cohort_verified.csv',index=False)
by_gate['phase22_policy_agreement']={f"{r.cohort}|{r.gate}":{'matches':int(r.matches),'scorable_denominator':int(r.scorable_designer_policy)} for r in phase22cohort.itertuples()}
by_gate['calibration_methods']=cal
(OUT/'final_metrics.json').write_text(json.dumps(by_gate,indent=2,default=str),encoding='utf-8')

# Chart: use default pyplot palette; figures based only on verified aggregate case outputs.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.size':10,'figure.dpi':140})
fig,ax=plt.subplots(figsize=(8.2,4.4))
labels=['Persistence','Linear','PCHIP','Harmonic','Adaptive','Local trend*']
vals=[means[x] for x in method_order]
bars=ax.bar(labels,vals)
ax.set_ylabel('Mean MAE / frozen station IQR (lower is better)')
ax.set_title('Reconstruction error, May 2025 (576 eligible gaps)')
ax.tick_params(axis='x',labelrotation=25)
for b,v in zip(bars,vals):ax.text(b.get_x()+b.get_width()/2,b.get_height()+.004,f'{v:.3f}',ha='center',fontsize=9)
ax.set_ylim(0,max(vals)*1.15)
fig.tight_layout();fig.savefig(FIG/'F1_method_errors.png');plt.close(fig)
fig,ax=plt.subplots(figsize=(7.6,4.2))
ax.bar([str(int(v)) for v in durations.gap_minutes],durations.accept_pct)
ax.set_ylabel('Accepted windows (%)');ax.set_xlabel('Gap duration (minutes)')
ax.set_ylim(0,100);ax.set_title('Frozen adaptive acceptance by scheduled duration')
for i,x in enumerate(durations.accept_pct):ax.text(i,x+2,f'{x:.1f}%',ha='center')
fig.tight_layout();fig.savefig(FIG/'F2_acceptance_by_duration.png');plt.close(fig)
fig,ax=plt.subplots(figsize=(7.6,4.2))
ax.bar(station.station,station.accepted_pct)
ax.set_ylabel('Accepted windows (%)');ax.set_ylim(0,100)
ax.tick_params(axis='x',labelrotation=25)
ax.set_title('Station-specific acceptance; Choptank abstains on every gap')
fig.tight_layout();fig.savefig(FIG/'F3_station_acceptance.png');plt.close(fig)
print(json.dumps({k:v for k,v in by_gate.items() if k not in ['phase22_policy_agreement','calibration_methods']},indent=2))
print('\nSTATIONS\n',station.to_string(index=False));print('\nDURATIONS\n',durations.to_string(index=False));print('\nCALIBRATION\n',caldf.to_string(index=False))
