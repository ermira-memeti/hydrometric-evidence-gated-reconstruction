#!/usr/bin/env python3
"""Phase 19: audited acquisition and chronologically separated masked-gap reconstruction.

The frozen Phase 18 model selection and normalizers are imported. New 2024-09-08 to
2024-09-14 records calibrate intervals, 09-15 to 09-21 tune the risk screen, and
09-22 to 10-05 form an untouched-by-this-implementation confirmation window.
EA validation is separate: Oct 16-23 calibration, Oct 24-31 tuning, Nov 5 only test.
Nov 1-4 were already evaluated in Phase 18 and are NEVER Phase 19 test cases.
This is an analysis plan fixed after verifying acquisition, NOT external preregistration.
"""
from __future__ import annotations
import csv,hashlib,io,json,math,sys,zipfile
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import beta
from phase18_reconstruction import predict, scale_from_visible

ROOT=Path(__file__).resolve().parents[1]
ZIP=ROOT/'source_archive/P4_19_results_to_upload.zip'
F18=ROOT/'baseline'
GAPS=(30,60,180,360)
METHODS=('persistence','linear','pchip','harmonic')
THRESH=.15
ALPHA=.10
RISK_LIMIT=.10
RISK_ALPHA=.05
GATE_GRID=(.03,.05,.07,.09,.12,.15,.20,.30)
SEED=20261106
MAIN_SPLITS={'cal':('2024-09-08','2024-09-14'),'tune':('2024-09-15','2024-09-21'),'test':('2024-09-22','2024-10-05')}
EA_SPLITS={'cal':('2026-10-16','2026-10-23'),'tune':('2026-10-24','2026-10-31'),'test':('2026-11-05','2026-11-05')}


def hsum(b):return hashlib.sha256(b).hexdigest()

def write_csv(df,name):
 p=ROOT/'results'/name;p.parent.mkdir(parents=True,exist_ok=True)
 df.to_csv(p,index=False,float_format='%.12g')
 return p

def read_evidence():
 with zipfile.ZipFile(ZIP) as z:
  prefix='phase19_output/'
  manifest=json.loads(z.read(prefix+'acquisition_manifest.json'))
  checks=pd.read_csv(io.BytesIO(z.read(prefix+'file_checksums.csv')))
  planned=json.loads(z.read(prefix+'frozen_request_plan.json'))
  if manifest['status']!='COMPLETE' or manifest['errors'] or manifest['tasks_completed']!=manifest['tasks_planned']:
   raise ValueError('Incomplete acquisition; do not silently evaluate missing files')
  if len(manifest['entries'])!=33 or len(checks)!=33:raise ValueError('Unexpected source count')
  check_by_file=checks.set_index('file').to_dict('index')
  audit=[];ob=[]; measures={}; station_meta={}
  for e in manifest['entries']:
   file=e['file'];bin=z.read(prefix+file); h=hsum(bin)
   ref=check_by_file[file]
   good=(h==e['sha256']==ref['sha256'] and len(bin)==int(e['bytes'])==int(ref['bytes']))
   audit.append({'provider':e['provider'],'station':e['station'],'kind':e['kind'],'source_file':file,'source_sha':h,'bytes':len(bin),'item_count':e['item_count'],'verified':good,'request_url':e['url'],'retrieved_utc':e['retrieved_utc']})
   if not good:raise ValueError('Source hash mismatch '+file)
   d=json.loads(bin)
   if e['kind']=='measure_metadata':
    for m in d['items']:
     key=m['@id'].replace('http://','https://');measures[key]=m
   elif e['kind']=='station_metadata':station_meta[(e['provider'],e['station'])]=d
   elif e['kind']=='observations':
    for i,v in enumerate(d['data']):
     if v.get('v') in (None,''):continue
     t=pd.to_datetime(v['t'],utc=True)
     if t.strftime('%Y-%m-%d')<e['window_start'] or t.strftime('%Y-%m-%d')>e['window_end']:
      raise ValueError('NOAA timestamp out of requested bounds')
     ob.append({'provider':'NOAA','station':e['station'],'series':'NOAA|'+e['station'],'timestamp':t,'value':float(v['v']),'unit':'m','reference':'NOAA:'+e['station']+':MSL','quality':v.get('q',''),'record_id':f"NOAA:{e['station']}:{t.isoformat()}", 'raw_source_identifier':f"{file}#data[{i}]",'source_file':file,'source_sha':h,'source_url':e['url'],'source_row_index':i,'measure_uri':'','datum_type':'NOAA station-specific MSL','record_origin':'public_api'})
   elif e['kind']=='continuous':
    for i,feature in enumerate(d['features']):
     v=feature['properties']; t=pd.to_datetime(v['time'],utc=True)
     if t.strftime('%Y-%m-%d')<e['window_start'] or t.strftime('%Y-%m-%d')>e['window_end']:
      raise ValueError('USGS timestamp out of requested bounds')
     if v.get('monitoring_location_id')!=e['station'] or v.get('parameter_code')!='00065':raise ValueError('USGS series mismatch')
     tsid=v['time_series_id']
     ob.append({'provider':'USGS','station':e['station'],'series':f"USGS|{e['station']}|{tsid}",'timestamp':t,'value':float(v['value']),'unit':v.get('unit_of_measure',''),'reference':f"USGS:{e['station']}:LOCAL_GAGE_ZERO",'quality':v.get('approval_status',''),'record_id':str(feature['id']),'raw_source_identifier':f"{file}#features[{i}]",'source_file':file,'source_sha':h,'source_url':e['url'],'source_row_index':i,'measure_uri':tsid,'datum_type':'local gage zero; no cross-station datum equation','record_origin':'public_api'})
   elif e['kind']=='readings':
    for i,v in enumerate(d['items']):
     t=pd.to_datetime(v['dateTime'],utc=True)
     if t.strftime('%Y-%m-%d')<e['window_start'] or t.strftime('%Y-%m-%d')>e['window_end']:
      raise ValueError('EA timestamp out of requested bounds')
     muri=v['measure'].replace('http://','https://')
     ob.append({'provider':'EA','station':e['station'],'series':f"EA|{e['station']}|{muri}",'timestamp':t,'value':float(v['value']),'unit':'m','reference':'','quality':'NOT_PUBLISHED_IN_READING','record_id':v['@id'],'raw_source_identifier':f"{file}#items[{i}]",'source_file':file,'source_sha':h,'source_url':e['url'],'source_row_index':i,'measure_uri':muri,'datum_type':'','record_origin':'public_api'})
  a=pd.DataFrame(audit)
  df=pd.DataFrame(ob)
  # The archived EA API writes http:// URI values, whereas earlier normalizations
  # used equivalent https:// URIs. Preserve the raw record @id and normalized URI.
  for idx,v in df[df.provider=='EA'].iterrows():
   m=measures.get(v.measure_uri)
   if not m:raise ValueError('EA missing measure metadata '+v.measure_uri)
   if m.get('stationReference')!=v.station:raise ValueError('EA station/measure mismatch')
   name=m.get('unitName','');datum=m.get('datumType','')
   if name=='mASD' and 'datumASD' in datum:ref=f'EA:{v.station}:ASD'
   elif name=='mAOD' and 'datumOD' in datum:ref='EA:ODN_NEWLYN'
   else:ref=f'EA:{v.station}:UNSPECIFIED'
   df.at[idx,'reference']=ref;df.at[idx,'datum_type']=datum
  if not df.value.map(math.isfinite).all():raise ValueError('Nonfinite observation')
  if df.record_id.duplicated().any():raise ValueError('Duplicate provider record id')
  if df.duplicated(['series','timestamp']).any():raise ValueError('Ambiguous series-time record')
  if df[['unit','reference','source_sha','source_url']].isna().any().any():raise ValueError('Missing evidence fields')
  if len(df)!=33584:raise ValueError('Unexpected observation count')
  if len(df[df.provider=='NOAA'])!=20160 or len(df[df.provider=='USGS'])!=5371 or len(df[df.provider=='EA'])!=8053:raise ValueError('Provider count mismatch')
  # Independently compare the four previously evaluated EA days against the old frozen observations.
  prev=pd.read_csv(ROOT/'baseline/phase18_ea_2026_canonical.csv')
  new=df[(df.provider=='EA') & df.timestamp.between('2026-11-01T00:00Z','2026-11-04T23:59Z')].copy()
  prev['timestamp']=pd.to_datetime(prev.timestamp_utc,utc=True)
  joined=prev.merge(new,how='outer',left_on=['measure_uri','timestamp'],right_on=['measure_uri','timestamp'],indicator=True,suffixes=('_18','_19'))
  if (joined['_merge']!='both').any() or len(joined)!=1534:raise ValueError('EA Phase18 overlap identity mismatch')
  if any(abs(joined.value_18-joined.value_19)>1e-12):raise ValueError('EA measurements revised since Phase18')
  overlaps=pd.DataFrame([{'period':'2026-11-01 through 2026-11-04','shared_observations':1534,'matched_values':1534,'changed_values':0,'in_phase19_confirmation':False,'exclusion_reason':'Already used in Phase18; do not re-use as unseen evidence'}])
  return df.sort_values(['series','timestamp']).reset_index(drop=True),a,overlaps,manifest,planned


def q_conformal(v,alpha=ALPHA):
 z=np.sort(np.asarray(list(v),float));n=len(z)
 if n==0:return float('inf')
 rank=math.ceil((n+1)*(1-alpha))
 if rank>n:return float('inf')
 return float(z[rank-1])


def windows_for_segment(g,step,startdate,enddate,cap,seed):
 # This function partitions by exact dated bounds before any reconstruction.
 date=g.timestamp.dt.strftime('%Y-%m-%d')
 part=g[(date>=startdate) & (date<=enddate)].copy().reset_index(drop=True)
 y=part.value.to_numpy(dtype=float); ts=part.timestamp
 if len(y)<20:return part,[],np.array([],int),y
 delta=ts.diff().dt.total_seconds().div(60)
 seg=(delta.isna()|delta.ne(step)).cumsum().to_numpy()
 return part,seg,delta.to_numpy(),y


def _positions(seg,length,cap,rng):
 n=len(seg)
 if n<length+8:return []
 eligible=np.array([start for start in range(4,n-length-4) if seg[start-4]==seg[start+length+3]],dtype=int)
 rng.shuffle(eligible); chosen=[]
 for start in eligible:
  if all((start+length+4<=other) or (other+length+4<=start) for other in chosen):chosen.append(int(start))
  if len(chosen)>=cap:break
 return sorted(chosen)


def create_cases(df,base_method,base_iqr):
 out=[];gaps=[];prof=[]
 for name,g in df.groupby('series',sort=True):
  g=g.sort_values('timestamp').reset_index(drop=True)
  provider=g.provider.iloc[0]
  splitset=EA_SPLITS if provider=='EA' else MAIN_SPLITS
  step=6 if provider=='NOAA' else 15
  if name not in base_iqr:raise ValueError('No Phase18 frozen IQR for '+name)
  iqr=base_iqr[name]
  diffs=g.timestamp.diff().dt.total_seconds().div(60)
  missing=int(sum(round(d/step)-1 for d in diffs[diffs>step]))
  prof.append({'series':name,'provider':provider,'station':g.station.iloc[0],'rows':len(g),'step_minutes':step,'unobserved_time_slots':missing,'reference':g.reference.iloc[0],'unit':g.unit.iloc[0],'phase18_frozen_iqr':iqr,'first':g.timestamp.min().isoformat(),'last':g.timestamp.max().isoformat()})
  for split,(first,last) in splitset.items():
   if provider=='EA' and split=='test':assert first=='2026-11-05'
   part,seg,diff,y=windows_for_segment(g,step,first,last,0,0)
   if len(part)<20:continue
   missing_within=sum(round(d/step)-1 for d in diff[~np.isnan(diff)] if d>step)
   gaps.append({'series':name,'split':split,'n_observed_rows':len(part),'missing_slots_inside_period':int(missing_within),'start_date':first,'end_date':last})
   for gap in GAPS:
    length=int(gap/step)
    cap=34 if (split=='test' and provider!='EA') else (5 if split=='test' else 18)
    dig=hashlib.sha256(f'{name}|{split}|{gap}|{SEED}'.encode()).digest()
    starts=_positions(seg,length,cap,np.random.default_rng(int.from_bytes(dig[:8],'big')))
    for j,start in enumerate(starts):
     stop=start+length
     # Verify all context and target records stay inside the same split.
     if not (seg[start-4]==seg[stop+3]):raise AssertionError('Natural interruption used')
     preds={m:predict(y,seg,start,length,step,m,bounds=(0,len(y))) for m in METHODS}
     truth=y[start:stop].copy();ls=scale_from_visible(y,start,length,iqr)
     selected=base_method[(name,gap)]
     for method,v in preds.items():
      error=np.abs(v-truth)
      out.append({'case_id':f"{name}|{split}|{gap}|{j:03d}",'series':name,'provider':provider,'station':g.station.iloc[0],'split':split,'gap_minutes':gap,'gap_samples':length,'method':method,'frozen_chosen_method':selected,'timestamp_start':part.timestamp.iloc[start].isoformat(),'timestamp_end':part.timestamp.iloc[stop-1].isoformat(),'date_utc':part.timestamp.iloc[start].strftime('%Y-%m-%d'),'mae':float(error.mean()),'rmse':float(np.sqrt(np.mean((v-truth)**2))),'max_abs_error':float(error.max()),'iqr':iqr,'normalized_mae':float(error.mean()/iqr),'normalized_max_error':float(error.max()/iqr),'visible_local_scale':ls,'scaled_max_error':float(error.max()/ls),'left_value':float(y[start-1]),'right_value':float(y[stop]),'left_record_id':part.record_id.iloc[start-1],'right_record_id':part.record_id.iloc[stop],'left_source_sha':part.source_sha.iloc[start-1],'right_source_sha':part.source_sha.iloc[stop],'left_source_file':part.source_file.iloc[start-1],'right_source_file':part.source_file.iloc[stop],'left_source_url':part.source_url.iloc[start-1],'right_source_url':part.source_url.iloc[stop],'hidden_record_ids':json.dumps(part.record_id.iloc[start:stop].tolist()),'truth_values_eval_only':json.dumps(np.round(truth,8).tolist()),'prediction_values':json.dumps(np.round(v,8).tolist()),'unit':g.unit.iloc[0],'reference':g.reference.iloc[0]})
 return pd.DataFrame(out),pd.DataFrame(prof),pd.DataFrame(gaps)


def add_interval_methods(cases,q_old):
 selected=cases[cases.method==cases.frozen_chosen_method].copy()
 # Calibrate on the first 7 historical days, separate from later tuning and confirmation.
 cal=selected[selected.split=='cal']
 pool={}
 by_series={}
 for (prov,gap),g in cal.groupby(['provider','gap_minutes']):
  group='EA' if prov=='EA' else 'MAIN' # NOAA and USGS pooled for MAIN.
 # pooling must combine NOAA/USGS, not separate them
 for (group,gap),g in cal.assign(group=np.where(cal.provider.eq('EA'),'EA','MAIN')).groupby(['group','gap_minutes']):
  pool[group,int(gap)]=(q_conformal(g.scaled_max_error),len(g))
 for (name,gap),g in cal.groupby(['series','gap_minutes']):
  by_series[name,int(gap)]=(q_conformal(g.scaled_max_error),len(g))
 # Cross-check no test residuals used in these quantiles.
 qrows=[]
 for (name,gap),(qst,nst) in sorted(by_series.items()):
  group='EA' if name.startswith('EA|') else 'MAIN'
  qp,npool=pool[group,gap]
  qrows.append({'series':name,'gap_minutes':gap,'group':group,'n_calibration_station_gap':nst,'n_calibration_pooled_gap':npool,'q_phase18_legacy':q_old[gap],'q_phase19_pooled':qp,'q_phase19_station':qst,'q_phase19_conservative':max(qp,qst)})
 qt=pd.DataFrame(qrows)
 selected=selected.merge(qt,on=['series','gap_minutes'],validate='many_to_one')
 for key,col in [('legacy','q_phase18_legacy'),('pooled','q_phase19_pooled'),('station','q_phase19_station'),('conservative','q_phase19_conservative')]:
  selected['interval_'+key]=selected[col]*selected.visible_local_scale
  selected['normalized_halfwidth_'+key]=selected['interval_'+key]/selected.iqr
  selected['covered_'+key]=(selected.max_abs_error<=selected['interval_'+key]+1e-12)
  selected['accepted_'+key]=(selected['normalized_halfwidth_'+key]<=THRESH)
 selected['high_error']=(selected.normalized_max_error>THRESH)
 return selected,qt


def clopper_pearson_upper(bad,n,alpha=RISK_ALPHA):
 if n==0:return 1.
 if bad==n:return 1.
 return float(beta.ppf(1-alpha,bad+1,n-bad))


def risk_screen(selected):
 # Candidate thresholds fixed, and chosen only from the middle development block.
 # EA and NOAA/USGS NEVER share a fitted risk threshold.
 rows=[];choices={}
 for group in ('MAIN','EA'):
  tune=selected[(selected.split=='tune') & ((selected.provider=='EA') if group=='EA' else (selected.provider!='EA'))].copy()
  for th in GATE_GRID:
   ss=tune[tune.normalized_halfwidth_conservative<=th]
   n=len(ss);bad=int(ss.high_error.sum());up=clopper_pearson_upper(bad,n)
   rows.append({'group':group,'candidate_normalized_halfwidth':th,'tuning_accepted':n,'tuning_bad':bad,'tuning_bad_rate':(bad/n if n else np.nan),'one_sided_95cp_upper':up,'eligible_by_configured_rule':(n>=20 and up<=RISK_LIMIT)})
  eligible=[r['candidate_normalized_halfwidth'] for r in rows if r['group']==group and r['eligible_by_configured_rule']]
  choices[group]=max(eligible) if eligible else None
 selected['risk_screen_threshold']=selected.provider.map(lambda p:choices['EA'] if p=='EA' else choices['MAIN'])
 selected['accepted_risk_screen']=selected.risk_screen_threshold.notna() & (selected.normalized_halfwidth_conservative<=selected.risk_screen_threshold)
 return selected,pd.DataFrame(rows),choices


def aggregate_metrics(cases,selected):
 method_rows=[]
 for scope,group in [('MAIN',cases[cases.provider!='EA']),('EA_NOV5',cases[cases.provider=='EA'])]:
  t=group[group.split=='test']
  for m,g in t.groupby('method'):
   method_rows.append({'scope':scope,'method':m,'n_windows':len(g),'mean_normalized_mae':float(g.normalized_mae.mean()),'mean_normalized_rmse':float(g.rmse.div(g.iqr).mean()),'median_normalized_mae':float(g.normalized_mae.median()),'high_error_fraction':float((g.normalized_max_error>THRESH).mean())})
  chosen=selected[(selected.split=='test') & ((selected.provider!='EA') if scope=='MAIN' else (selected.provider=='EA'))]
  if len(chosen):
   method_rows.append({'scope':scope,'method':'phase18_frozen_adaptive','n_windows':len(chosen),'mean_normalized_mae':float(chosen.normalized_mae.mean()),'mean_normalized_rmse':float(chosen.rmse.div(chosen.iqr).mean()),'median_normalized_mae':float(chosen.normalized_mae.median()),'high_error_fraction':float(chosen.high_error.mean())})
  # Data-rich, but dependent, windows. Never use a 1/sqrt(N) binomial CI here.
 gates=[]
 for scope,group in [('MAIN',selected[(selected.provider!='EA')&(selected.split=='test')]),('EA_NOV5',selected[(selected.provider=='EA')&(selected.split=='test')])]:
  for gate in ('legacy','pooled','station','conservative','risk_screen'):
   accepts=group[f'accepted_{gate}']
   accepted=group[accepts]
   icol='conservative' if gate=='risk_screen' else gate
   cov=group[f'covered_{icol}'].mean() if len(group) else float('nan')
   gates.append({'scope':scope,'gate':gate,'n_test_windows':len(group),'accepted':len(accepted),'abstained':len(group)-len(accepted),'acceptance_rate':float(accepts.mean()) if len(group) else float('nan'),'high_error_accepted':int(accepted.high_error.sum()),'high_error_fraction_accepted':float(accepted.high_error.mean()) if len(accepted) else np.nan,'whole_gap_interval_coverage':float(cov),'mean_full_interval_width_over_frozen_iqr':float((2*group[f'normalized_halfwidth_{icol}']).mean()) if len(group) else float('nan'),'accepted_mean_normalized_mae':float(accepted.normalized_mae.mean()) if len(accepted) else np.nan})
 return pd.DataFrame(method_rows),pd.DataFrame(gates)


def by_gap(selected):
 out=[]
 for (scope,duration),g in selected[selected.split=='test'].assign(scope=lambda d:np.where(d.provider.eq('EA'),'EA_NOV5','MAIN')).groupby(['scope','gap_minutes']):
  for gate in ('legacy','pooled','station','conservative','risk_screen'):
   a=g[g[f'accepted_{gate}']];interval='conservative' if gate=='risk_screen' else gate
   out.append({'scope':scope,'gap_minutes':duration,'gate':gate,'total':len(g),'accepted':len(a),'high_error_accepted':int(a.high_error.sum()),'accepted_bad_fraction':float(a.high_error.mean()) if len(a) else np.nan,'interval_coverage':float(g[f'covered_{interval}'].mean())})
 return pd.DataFrame(out)


def cluster_bootstrap(selected,reps=2000):
 g=selected[(selected.provider!='EA')&(selected.split=='test')].copy()
 if len(g)==0:return pd.DataFrame()
 g['cluster']=g.station+'|'+g.date_utc
 clusters=[v for _,v in g.groupby('cluster')]
 rng=np.random.default_rng(SEED+3)
 results=[]
 for metric in ['covered_legacy','covered_pooled','covered_station','covered_conservative','accepted_legacy','accepted_pooled','accepted_station','accepted_conservative']:
  v=[]
  for j in range(reps):
   ix=rng.integers(0,len(clusters),len(clusters))
   a=np.concatenate([clusters[k][metric].to_numpy(dtype=float) for k in ix]);v.append(float(np.mean(a)))
  results.append({'metric':metric,'observed':float(g[metric].mean()),'cluster_boot_95_low':float(np.quantile(v,.025)),'cluster_boot_95_high':float(np.quantile(v,.975)),'units_resampled':'station-by-UTC-day blocks','n_blocks':len(clusters),'n_bootstrap':reps})
 return pd.DataFrame(results)


def novelty_warnings(df,methods,gate):
 return {'qualification':'Expert-independent software experiment; sensor accuracy NOT independently validated','phase19_caveat':'Method choices fixed from Phase18, but Phase19 protocol/analysis devised after inspection of acquisition sizes. Dates were predetermined before acquisition; not externally preregistered.','no_temporal_guarantee':'Conformal quantile coverage requires exchangeability assumptions that temporally dependent water-level windows may violate. Block-bootstrap results are exploratory.','not_a_new_predictor':'Phase18 adaptive reconstruction is a selection among standard linear, PCHIP and harmonic baselines; no new reconstruction architecture established.','phase18_already_seen':'EA 2026-11-01 to 2026-11-04 excluded from Phase19 confirmation.','natural_missing':'Naturally missing records have no reference truth; artificial masked observed records are used for error evaluation.','no_cross_station_comparison':'All predictions within individual quantity+station+measure+datum identity only.'}


def main():
 (ROOT/'results').mkdir(exist_ok=True);(ROOT/'docs').mkdir(exist_ok=True)
 df,source,overlap,manifest,plan=read_evidence()
 base=pd.read_csv(F18/'model_selection.csv');base_i=pd.read_csv(F18/'series_profiles.csv');base_q=pd.read_csv(F18/'calibration_quantiles.csv')
 frozen={(r.series,int(r.gap_minutes)):r.chosen_method for r in base.itertuples()}
 iqr={r.series:float(r.training_iqr) for r in base_i.itertuples()}
 qo={int(r.gap_minutes):float(r.quantile_multiplier) for r in base_q.itertuples()}
 df.timestamp=pd.to_datetime(df.timestamp,utc=True)
 # Units and datum references are kept unchanged and verified across each time series.
 for name,g in df.groupby('series'):
  if len(g.unit.unique())!=1 or len(g.reference.unique())!=1:raise ValueError('Inconsistent series metadata '+name)
  if name not in iqr or any((name,k) not in frozen for k in GAPS):raise ValueError('New/unmatched series; do not silently model '+name)
 cases,profiles,coverage=create_cases(df,frozen,iqr)
 chosen,quant=add_interval_methods(cases,qo)
 chosen,risk_grid,risk_threshold=risk_screen(chosen)
 methods,gate=aggregate_metrics(cases,chosen)
 duration=by_gap(chosen)
 boot=cluster_bootstrap(chosen,reps=1200)
 # Freshness/overlap and natural missingness explicitly audited before scoring.
 fresh=pd.DataFrame([{'provider':prov,'n_observations':len(g),'n_unseen_relative_phase18':(len(g) if prov!='EA' else len(g)-1534),'n_previously_seen_phase18':(1534 if prov=='EA' else 0),'role':'PRIMARY_FROZEN_CONFIRMATION' if prov!='EA' else 'SUPPLEMENTARY_NOV5_ONLY'} for prov,g in df.groupby('provider')])
 # Build record-linked evidence subgraph for primary confirmation windows; no hidden truths in it.
 from rdflib import Graph,Namespace,URIRef,Literal
 from rdflib.namespace import RDF,XSD
 SOSA=Namespace('http://www.w3.org/ns/sosa/'); PROV=Namespace('http://www.w3.org/ns/prov#'); EX=Namespace('https://example.org/paper4/phase19/')
 graph=Graph();graph.bind('sosa',SOSA);graph.bind('prov',PROV);graph.bind('p19',EX)
 tc=chosen[(chosen.split=='test')&(chosen.provider!='EA')]
 for r in tc.itertuples():
  node=EX['gap/'+hashlib.sha256(r.case_id.encode()).hexdigest()[:24]]
  graph.add((node,RDF.type,EX.Reconstruction));graph.add((node,EX.series,Literal(r.series)));graph.add((node,EX.method,Literal(r.method)))
  graph.add((node,EX.gapMinutes,Literal(int(r.gap_minutes),datatype=XSD.integer)))
  graph.add((node,EX.predictionIntervalHalfWidth,Literal(float(r.interval_conservative),datatype=XSD.double)))
  graph.add((node,EX.unit,Literal(r.unit)));graph.add((node,EX.referenceDatum,Literal(r.reference)))
  graph.add((node,EX.accepted,Literal(bool(r.accepted_risk_screen),datatype=XSD.boolean)))
  for side in ('left','right'):
   obs=EX['observation/'+hashlib.sha256(getattr(r,side+'_record_id').encode()).hexdigest()[:24]]
   graph.add((obs,RDF.type,SOSA.Observation));graph.add((node,PROV.used,obs))
   graph.add((obs,EX.sourceSHA256,Literal(getattr(r,side+'_source_sha'))))
   graph.add((obs,PROV.wasDerivedFrom,URIRef(getattr(r,side+'_source_url'))))
   graph.add((obs,EX.recordIdentifier,Literal(getattr(r,side+'_record_id'))))
 (ROOT/'results/confirmation_provenance.ttl').write_text(graph.serialize(format='turtle'))
 for name,data in [('source_integrity.csv',source),('canonical_observations.csv',df.assign(timestamp=lambda x:x.timestamp.dt.strftime('%Y-%m-%dT%H:%M:%SZ'))),('phase18_overlap_audit.csv',overlap),('series_profiles.csv',profiles),('split_coverage.csv',coverage),('freshness_audit.csv',fresh),('all_masked_case_predictions.csv',cases),('interval_quantiles.csv',quant),('selected_window_predictions.csv',chosen),('risk_screen_tuning.csv',risk_grid),('heldout_methods.csv',methods),('heldout_gate_summary.csv',gate),('heldout_by_gap.csv',duration),('descriptive_block_bootstrap.csv',boot)]:write_csv(data,name)
 summary={'archive_source_file_count':int(len(source)),'original_hash_verification_success':int(source.verified.sum()),'raw_observation_entries':int(len(df)),'new_relative_phase18':int(fresh.n_unseen_relative_phase18.sum()),'primary_new_observations':int(len(df[df.provider!='EA'])),'ea_nov5_rows':int(((df.provider=='EA') & (df.timestamp.dt.strftime('%Y-%m-%d')=='2026-11-05')).sum()),'n_series':int(profiles.shape[0]),'total_masked_cases':int(cases.case_id.nunique()),'primary_test_windows':int(len(tc)),'ea_nov5_test_windows':int(len(chosen[(chosen.split=='test') & (chosen.provider=='EA')])),'risk_gate_threshold_chosen':risk_threshold,'rng_seed':SEED,'nominal_prediction_coverage':1-ALPHA,'physical_instrument_uncertainty':False,'warnings':novelty_warnings(df,methods,gate)}
 (ROOT/'results/SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
 print('SUMMARY',json.dumps(summary,indent=2))
 print('\nMETHODS\n',methods.to_string(index=False))
 print('\nGATES\n',gate.to_string(index=False))
 print('\nRISK SCREEN\n',risk_grid.to_string(index=False))
 print('\nCOVERAGE\n',coverage.to_string(index=False))
 return summary
if __name__=='__main__':main()
