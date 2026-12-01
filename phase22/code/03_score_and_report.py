#!/usr/bin/env python3
"""Score G0-G3 outputs against internally frozen designer policy labels.
Read expectations ONLY AFTER decisions are already written to disk.
These labels are NOT physical ground truth nor independent expert adjudication.
"""
import csv, hashlib, json, platform, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];IN=ROOT/'inputs';OUT=ROOT/'results';FROZEN=ROOT/'frozen_protocol'/'P4_Phase22_Frozen_Protocol_v1'
def readcsv(path):
 with open(path,newline='',encoding='utf8') as f:return list(csv.DictReader(f))
def save(path,items):
 if not items:return
 with open(path,'w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(items[0]));w.writeheader();w.writerows(items)
claims=readcsv(FROZEN/'claim_task_register_v1.csv')
inputs={x['task_id']:x for x in json.loads((IN/'evaluation_input_snapshots.json').read_text())}
outputs=[json.loads(line) for line in (OUT/'case_level_decisions.jsonl').read_text().splitlines()]
results={(x['task_id'],x['gate']):x for x in outputs}
assert len(results)==140 and len(claims)==35 and len(inputs)==35
# Deterministic, byte-comparable outputs for clean-room reproduction (timing fields removed).
stable_keys=['task_id','gate','claim_scope','decision','reason_codes','used_source_ids','reference_version','evidence_valid_at','evidence_known_at','error_if_any']
stable=[{k:r[k] for k in stable_keys} for r in sorted(outputs,key=lambda x:(x['task_id'],x['gate']))]
(OUT/'stable_decision_tuples.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in stable),encoding='utf8')
allowed=set(json.loads((FROZEN/'policy_rules_v1.json').read_text())['reason_codes'])
for d in outputs:
 assert set(d['reason_codes']).issubset(allowed),('unregistered reason',d)
 assert d['error_if_any'] is None
 asof=inputs[d['task_id']]['as_of_time'];known=d['evidence_known_at']
 if d['gate'] in ('G2','G3') and d['decision']=='ACCEPT_ABSOLUTE_ELEVATION':
  assert known not in ('UNKNOWN',None),(d['task_id'],'accepted unknown known_at')
  assert asof=='UNKNOWN' or known<=asof,(d['task_id'],'future leakage')
  assert inputs[d['task_id']]['requested_reference']==inputs[d['task_id']]['applicable_reference']
  assert inputs[d['task_id']]['datum_frame_compatible']
 if d['gate']!='G0' and inputs[d['task_id']]['cohort']!='SYNTHETIC_POLICY':
  assert d['used_source_ids'],(d['task_id'],'missing source trace')
exact_parity=[]; differences=[]
scored=[]; percohort=defaultdict(lambda:defaultdict(list))
for r in claims:
 tid=r['task_id'];cohort=r['cohort'];expect=r['frozen_policy_expectation']
 for gate in ('G0','G1','G2','G3'):
  x=results[(tid,gate)]
  scored.append({'task_id':tid,'cohort':cohort,'event_id':r['event_id'],'station_id':r['station_id'],'gate':gate,'frozen_designer_expectation':expect,'prediction':x['decision'],'scorable_policy_decision':expect!='NOT_ASSESSED','policy_agreement':'' if expect=='NOT_ASSESSED' else str(x['decision']==expect),'unconditional_acceptance':x['decision'].startswith('ACCEPT_'),'source_ids':';'.join(x['used_source_ids']),'reason_codes':';'.join(x['reason_codes']),'physical_truth':'UNKNOWN_NOT_ADJUDICATED'})
  percohort[(cohort,gate)]['rows'].append((tid,expect,x['decision']))
 a=results[(tid,'G2')];b=results[(tid,'G3')]
 fields=['claim_scope','decision','reason_codes','used_source_ids','reference_version','evidence_valid_at','evidence_known_at','error_if_any']
 mismatches=[k for k in fields if a[k]!=b[k]]
 if mismatches:exact_parity.append({'task_id':tid,'mismatch_fields':';'.join(mismatches)})
 c=results[(tid,'G1')]
 if c['decision']!=a['decision']:
  differences.append({'task_id':tid,'cohort':cohort,'event_id':r['event_id'],'static_G1':c['decision'],'temporal_G2':a['decision'],'expected_designer_policy':expect,'G1_reason':';'.join(c['reason_codes']),'G2_reason':';'.join(a['reason_codes'])})
save(OUT/'scored_against_designer_labels.csv',scored)
save(OUT/'G1_G2_decision_changes.csv',differences)
# Always create a metadata file even when there are no disagreements.
(OUT/'G2_G3_exact_parity.json').write_text(json.dumps({'n_tasks':len(claims),'mismatch_count':len(exact_parity),'mismatches':exact_parity},indent=2)+'\n')
summary=[]
for cohort in ('DOCUMENTARY','POSITIVE_SOURCE_CONTROL','SYNTHETIC_POLICY'):
 for gate in ('G0','G1','G2','G3'):
  z=percohort[(cohort,gate)]['rows']; scored_rows=[(i,e,p) for i,e,p in z if e!='NOT_ASSESSED']
  accepted=sum(p.startswith('ACCEPT_') for _,e,p in z)
  bad_accept=sum(p.startswith('ACCEPT_') and e in ('DEFER','QUALIFY') for _,e,p in z)
  wrong_defer=sum(p=='DEFER' and e.startswith('ACCEPT_') for _,e,p in z)
  summary.append({'cohort':cohort,'gate':gate,'tasks':len(z),'scorable_designer_policy':len(scored_rows),'matches':sum(e==p for _,e,p in scored_rows),'unconditional_acceptances':accepted,'unconditional_acceptances_when_designer_expects_defer_or_qualify':bad_accept,'unjustified_deferrals_by_designer_policy':wrong_defer,'physical_fault_accuracy':'NOT_ASSESSABLE'})
save(OUT/'comparison_by_cohort.csv',summary)
# Event-level reporting, no pseudo-independent 13 observational tasks.
events=[]
for event in sorted(set(c['event_id'] for c in claims if c['cohort']=='DOCUMENTARY')):
 group=[r for r in claims if r['event_id']==event]
 e={'event_id':event,'station_id':group[0]['station_id'],'n_documentary_claims':len(group)}
 for gate in ('G0','G1','G2','G3'):
  s=[results[(r['task_id'],gate)]['decision'] for r in group]
  e[gate+'_decisions']=';'.join(r['task_id']+':'+d for r,d in zip(group,s))
  e[gate+'_policy_agreement']=sum(results[(r['task_id'],gate)]['decision']==r['frozen_policy_expectation'] for r in group if r['frozen_policy_expectation']!='NOT_ASSESSED')
 events.append(e)
save(OUT/'event_level_comparison.csv',events)
times=readcsv(OUT/'timing_repeats.csv')
metrics=[]
for gate in ('G0','G1','G2','G3'):
 ts=[float(r['runtime_ms']) for r in times if r['gate']==gate]
 peaks=[int(r['sampled_peak_python_allocation_bytes']) for r in times if r['gate']==gate and r['sampled_peak_python_allocation_bytes']]
 metrics.append({'gate':gate,'timed_task_evaluations':len(ts),'median_runtime_ms_per_task':round(statistics.median(ts),6),'p95_ms_per_task':round(sorted(ts)[int(0.95*(len(ts)-1))],6),'max_sampled_python_peak_allocation_bytes':max(peaks) if peaks else 'UNKNOWN','memory_metric_qualification':'tracemalloc Python allocations; not OS RSS; not station sensor latency'})
save(OUT/'runtime_summary.csv',metrics)
# Scoring-level QA
D=[s for s in summary if s['cohort']=='DOCUMENTARY']
S=[s for s in summary if s['cohort']=='SYNTHETIC_POLICY']
P=[s for s in summary if s['cohort']=='POSITIVE_SOURCE_CONTROL']
assert all(x['matches']==12 and x['scorable_designer_policy']==12 for x in D if x['gate'] in ('G1','G2','G3'))
assert all(x['matches']==10 for x in S if x['gate'] in ('G2','G3'))
assert all(x['matches']==12 for x in P)
assert not exact_parity
assert len(differences)==2 and all(x['cohort']=='SYNTHETIC_POLICY' for x in differences)
expected_invalid_reasons=set()
for r in claims:
 for reason in r['expected_reason'].split(';'):
  if reason not in allowed:expected_invalid_reasons.add(reason)
# Excluded D02 is evaluation-only NOT_ASSESSED, all four validators output DEFER.
assert next(r for r in claims if r['task_id']=='D02')['frozen_policy_expectation']=='NOT_ASSESSED'
assert all(results[('D02',g)]['decision']=='DEFER' for g in ('G0','G1','G2','G3'))
meta={'protocol_version':'1.0.0','archive_immutable':True,'tasks':35,'documentary_events':7,'documentary_claims':13,'documentary_scorable':12,'excluded_D02':'numeric truth not observed; four gate outcomes remain DEFER','valid_stage_controls':12,'synthetic_variants':10,'G1_G2_change_count':len(differences),'G1_G2_changed_task_ids':[x['task_id'] for x in differences],'G1_G2_changed_documentary_count':sum(x['cohort']=='DOCUMENTARY' for x in differences),'G2_G3_exact_tuple_mismatches':len(exact_parity),'nonstandard_reasons_in_frozen_expectations':sorted(expected_invalid_reasons),'physical_ground_truth':'NOT_AVAILABLE','external_review':'NOT_PERFORMED','pySHACL':'NOT_RUN','policy_success':'YES: G2 and G3 meet frozen software conformance gates; no independent sensor-error improvement demonstrated'}
(OUT/'research_status.json').write_text(json.dumps(meta,indent=2)+'\n')
print('SUMMARY')
for s in summary:print(s)
print('STATIC VS TIME-AWARE CHANGES:',differences)
print('INVALID REASONS IN FROZEN EXPECTATIONS:',sorted(expected_invalid_reasons))
print('G2-G3 exact tuple parity:',len(claims)-len(exact_parity),'/',len(claims))
print('METRICS',metrics)
