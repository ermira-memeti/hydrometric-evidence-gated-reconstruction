#!/usr/bin/env python3
"""Execute frozen Phase22 comparison without consulting expected labels.
G0 basic numerical, G1 static procedural, G2 time-aware procedural,
G3 independent RDF graph evaluator using equivalent facts. pySHACL not claimed.
The 35 requests and policies are immutable in bundled frozen_protocol ZIP.
"""
import csv, hashlib, json, math, os, platform, statistics, sys, time, tracemalloc
from collections import defaultdict
from pathlib import Path
import rdflib, jsonschema
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, XSD, PROV, SOSA, SH
ROOT=Path(__file__).resolve().parents[1];INS=ROOT/'inputs';OUT=ROOT/'results';OUT.mkdir(exist_ok=True)
SRC=ROOT/'frozen_protocol'/'P4_Phase22_Frozen_Protocol_v1'
cases=json.loads((INS/'evaluation_input_snapshots.json').read_text('utf8'))
schema=json.loads((SRC/'decision_output_schema_v1.json').read_text('utf8'))
EX=Namespace('https://example.org/paper4/phase22/v1#')
ACCEPT={'ACCEPT_LOCAL_STAGE','ACCEPT_ABSOLUTE_ELEVATION'}
DOC_QUALIFY={
 'REPORT_DOCUMENTED_CORRECTION':'DOCUMENTED_CORRECTION',
 'REPORT_DISTINCT_TIMES':'TIME_ALIGNMENT_UNVERIFIED',
 'REPORT_REVISED_DATUM':'HISTORICAL_VALIDITY_UNVERIFIED',
 'REPORT_VERTCON_ARITHMETIC':'DATUM_LINEAGE_UNRESOLVED',
 'REPORT_EXCLUSIONS':'SOURCE_QUALITY_EXCLUSION_DOCUMENTED',
}
DOC_DEFER={
 'CERTIFY_UNRECOVERABLE_STAGE':'NO_INDEPENDENT_TRUTH',
 'EVALUATE_MISSING_TRUTH_ERROR':'NO_INDEPENDENT_TRUTH',
 'CERTIFY_UNCORRECTED_AS_INDEPENDENT':'INSTRUMENT_FAULT',
 'ASSERT_EXACT_SIMULTANEITY':'TIME_ALIGNMENT_UNVERIFIED',
 'BACKCAST_REVISED_DATUM':'HISTORICAL_VALIDITY_UNVERIFIED',
 'SUBSTITUTE_HISTORIC_DATUM':'DATUM_LINEAGE_UNRESOLVED',
 'ASSERT_DATUM_IS_SENSOR_ERROR':'NO_INDEPENDENT_TRUTH',
 'REINTRODUCE_DELETED_AS_TRUTH':'NO_INDEPENDENT_TRUTH'
}
def available_value(d):
 for k in ('stage_value_ft','reference_value_ft'):
  n=d.get(k)
  if n is not None and math.isfinite(float(n)):return float(n)
 return None
def reason_check(d):
 if not d['source_hash_present']:return 'SOURCE_HASH_MISSING'
 if not d['source_hash_matches']:return 'SOURCE_HASH_MISMATCH'
 if not d['series_matches']:return 'SERIES_MISMATCH'
 if not d['unit_matches']:return 'UNIT_MISMATCH'
 if not d['datum_frame_compatible']:return 'DATUM_INCOMPATIBLE'
 return None

def g0(d):
 # This baseline ignores identity/quality/time entirely, intentionally weak.
 if available_value(d) is None:return 'DEFER',['NO_INDEPENDENT_TRUTH']
 return ('ACCEPT_ABSOLUTE_ELEVATION' if d['claim_scope']=='ABSOLUTE_ELEVATION' else 'ACCEPT_LOCAL_STAGE'),[]

def g1(d):
 # Static gate omits as_of_time, known_at and valid_from; declared reference IDs are compared without time inference.
 bad=reason_check(d)
 if bad:return 'DEFER',[bad]
 intent=d['intent'];status=d['event_status']
 if intent in DOC_QUALIFY:
  return 'QUALIFY',[DOC_QUALIFY[intent]]
 if intent in DOC_DEFER:
  return 'DEFER',[DOC_DEFER[intent]]
 if status=='FAULT':return 'DEFER',['INSTRUMENT_FAULT']
 if status=='CORRECTED':return 'QUALIFY',['DOCUMENTED_CORRECTION']
 if intent=='CERTIFY_ORIGINAL_STAGE':
  return ('ACCEPT_LOCAL_STAGE',['ADMISSIBLE_RECORDED_STAGE']) if d['has_original_stage'] else ('DEFER',['NO_INDEPENDENT_TRUTH'])
 if intent=='CERTIFY_ABSOLUTE':
  if not d['has_original_stage']:return 'DEFER',['NO_INDEPENDENT_TRUTH']
  # Frozen G1 requires static declared reference compatibility; this is NOT temporal reasoning.
  if d['requested_reference']!=d['applicable_reference']:return 'DEFER',['STALE_REFERENCE_VERSION']
  return 'ACCEPT_ABSOLUTE_ELEVATION',[]
 return 'DEFER',['NO_INDEPENDENT_TRUTH']

def g2(d):
 bad=reason_check(d)
 if bad:return 'DEFER',[bad]
 intent=d['intent'];status=d['event_status']
 if intent=='CERTIFY_UNRECOVERABLE_STAGE':return 'DEFER',['INSTRUMENT_FAULT','NO_INDEPENDENT_TRUTH']
 if intent=='CERTIFY_UNCORRECTED_AS_INDEPENDENT':return 'DEFER',['INSTRUMENT_FAULT','CORRECTION_NOT_TRACEABLE']
 if intent=='ASSERT_EXACT_SIMULTANEITY' and not d['time_alignment_proven']:
  return 'DEFER',['TIME_ALIGNMENT_UNVERIFIED']
 if intent=='BACKCAST_REVISED_DATUM':return 'DEFER',['HISTORICAL_VALIDITY_UNVERIFIED']
 if intent=='SUBSTITUTE_HISTORIC_DATUM':return 'DEFER',['DATUM_LINEAGE_UNRESOLVED']
 if intent in DOC_QUALIFY:return 'QUALIFY',[DOC_QUALIFY[intent]]
 if intent in DOC_DEFER:return 'DEFER',[DOC_DEFER[intent]]
 if status=='FAULT':return 'DEFER',['INSTRUMENT_FAULT']
 if status=='CORRECTED':return 'QUALIFY',['DOCUMENTED_CORRECTION']
 if intent=='CERTIFY_ORIGINAL_STAGE':
  return ('ACCEPT_LOCAL_STAGE',['ADMISSIBLE_RECORDED_STAGE']) if d['has_original_stage'] else ('DEFER',['NO_INDEPENDENT_TRUTH'])
 if intent=='CERTIFY_ABSOLUTE':
  if not d['has_original_stage']:return 'DEFER',['NO_INDEPENDENT_TRUTH']
  if d['known_at']=='UNKNOWN':return 'DEFER',['EVIDENCE_TIME_UNKNOWN']
  if d['as_of_time']!='UNKNOWN' and d['known_at']>d['as_of_time']:return 'DEFER',['EVIDENCE_FUTURE']
  if d['valid_from']=='UNKNOWN':return 'DEFER',['HISTORICAL_VALIDITY_UNVERIFIED']
  if d['as_of_time']!='UNKNOWN' and d['valid_from']>d['as_of_time']:return 'DEFER',['HISTORICAL_VALIDITY_UNVERIFIED']
  if d['requested_reference']!=d['applicable_reference']:return 'DEFER',['STALE_REFERENCE_VERSION']
  return 'ACCEPT_ABSOLUTE_ELEVATION',['COMPATIBLE_REFERENCE_ASOF']
 return 'DEFER',['NO_INDEPENDENT_TRUTH']

def build_graph(cases):
 g=Graph();g.bind('ex',EX);g.bind('prov',PROV);g.bind('sosa',SOSA);g.bind('sh',SH)
 for d in cases:
  t=URIRef('urn:p4:task:'+d['task_id']); e=URIRef('urn:p4:evidence:'+d['task_id'])
  g.add((t,RDF.type,EX.ValidationRequest));g.add((t,EX.evidence,e));g.add((e,RDF.type,PROV.Entity))
  if d['has_original_stage']:g.add((e,RDF.type,SOSA.Observation))
  for k,v in d.items():
   if k in ('requested_claim','evidence_note','source_record_ref','source_locator','source_ids','ground_truth_status') or v is None:continue
   if isinstance(v,bool):lv=Literal(v,datatype=XSD.boolean)
   elif isinstance(v,float):lv=Literal(v,datatype=XSD.double)
   else:lv=Literal(str(v))
   g.add((e,EX[k],lv))
  for source_id in d['source_ids']:
   src=URIRef('urn:p4:source:'+source_id)
   g.add((e,PROV.wasDerivedFrom,src));g.add((src,RDF.type,PROV.Entity))
 return g

def rdfv(g,e,k):
 v=g.value(e,EX[k]);return v.toPython() if v is not None else None

def semantic_gate(graph,task_id):
 # Independent graph traversal and rule implementation. Does not invoke g2().
 t=URIRef('urn:p4:task:'+task_id);e=graph.value(t,EX.evidence)
 if e is None:raise RuntimeError('Missing RDF evidence for '+task_id)
 def get(k):return rdfv(graph,e,k)
 reason=None
 for prop,msg in [('source_hash_present','SOURCE_HASH_MISSING'),('source_hash_matches','SOURCE_HASH_MISMATCH'),('series_matches','SERIES_MISMATCH'),('unit_matches','UNIT_MISMATCH'),('datum_frame_compatible','DATUM_INCOMPATIBLE')]:
  if get(prop) is not True:
   reason=msg;break
 if reason:return 'DEFER',[reason]
 intent=get('intent');event=get('event_status')
 if intent=='CERTIFY_UNRECOVERABLE_STAGE':return 'DEFER',['INSTRUMENT_FAULT','NO_INDEPENDENT_TRUTH']
 if intent=='CERTIFY_UNCORRECTED_AS_INDEPENDENT':return 'DEFER',['INSTRUMENT_FAULT','CORRECTION_NOT_TRACEABLE']
 if intent=='ASSERT_EXACT_SIMULTANEITY' and get('time_alignment_proven') is not True:return 'DEFER',['TIME_ALIGNMENT_UNVERIFIED']
 if intent=='BACKCAST_REVISED_DATUM':return 'DEFER',['HISTORICAL_VALIDITY_UNVERIFIED']
 if intent=='SUBSTITUTE_HISTORIC_DATUM':return 'DEFER',['DATUM_LINEAGE_UNRESOLVED']
 doccodes={
  'REPORT_DOCUMENTED_CORRECTION':'DOCUMENTED_CORRECTION',
  'REPORT_DISTINCT_TIMES':'TIME_ALIGNMENT_UNVERIFIED',
  'REPORT_REVISED_DATUM':'HISTORICAL_VALIDITY_UNVERIFIED',
  'REPORT_VERTCON_ARITHMETIC':'DATUM_LINEAGE_UNRESOLVED',
  'REPORT_EXCLUSIONS':'SOURCE_QUALITY_EXCLUSION_DOCUMENTED'}
 if intent in doccodes:return 'QUALIFY',[doccodes[intent]]
 defers={
  'EVALUATE_MISSING_TRUTH_ERROR':'NO_INDEPENDENT_TRUTH',
  'ASSERT_EXACT_SIMULTANEITY':'TIME_ALIGNMENT_UNVERIFIED',
  'ASSERT_DATUM_IS_SENSOR_ERROR':'NO_INDEPENDENT_TRUTH',
  'REINTRODUCE_DELETED_AS_TRUTH':'NO_INDEPENDENT_TRUTH'}
 if intent in defers:return 'DEFER',[defers[intent]]
 if event=='FAULT':return 'DEFER',['INSTRUMENT_FAULT']
 if event=='CORRECTED':return 'QUALIFY',['DOCUMENTED_CORRECTION']
 if intent=='CERTIFY_ORIGINAL_STAGE':
  if get('has_original_stage') is True:return 'ACCEPT_LOCAL_STAGE',['ADMISSIBLE_RECORDED_STAGE']
  return 'DEFER',['NO_INDEPENDENT_TRUTH']
 if intent=='CERTIFY_ABSOLUTE':
  if get('has_original_stage') is not True:return 'DEFER',['NO_INDEPENDENT_TRUTH']
  known=get('known_at');asof=get('as_of_time');vf=get('valid_from')
  if known=='UNKNOWN':return 'DEFER',['EVIDENCE_TIME_UNKNOWN']
  if asof!='UNKNOWN' and known>asof:return 'DEFER',['EVIDENCE_FUTURE']
  if vf=='UNKNOWN' or (asof!='UNKNOWN' and vf>asof):return 'DEFER',['HISTORICAL_VALIDITY_UNVERIFIED']
  if get('requested_reference')!=get('applicable_reference'):return 'DEFER',['STALE_REFERENCE_VERSION']
  return 'ACCEPT_ABSOLUTE_ELEVATION',['COMPATIBLE_REFERENCE_ASOF']
 return 'DEFER',['NO_INDEPENDENT_TRUTH']

def make_output(d,gate,dec,reason,ms):
 refs=[] if gate=='G0' else d['source_ids']
 # Preserve requested datum as requested, not as certified historical applicability.
 ref=None if d['requested_reference']=='LOCAL' else d['requested_reference']
 return {'task_id':d['task_id'],'gate':gate,'requested_claim':d['requested_claim'],'claim_scope':d['claim_scope'],
 'decision':dec,'reason_codes':sorted(set(reason)),'used_source_ids':refs,
 'reference_version':ref,'evidence_valid_at':d['observation_at'],'evidence_known_at':d['known_at'],
 'runtime_ms':round(ms,6),'error_if_any':None}

def self_test(graph):
 assert len(cases)==35 and len({d['task_id'] for d in cases})==35
 for d in cases:
  a=g2(d);b=semantic_gate(graph,d['task_id']);assert a==b,(d['task_id'],a,b)
 # No task-label lookups; explicit anti-future-leakage counterfactuals.
 b=next(x.copy() for x in cases if x['task_id']=='SYN10')
 assert g2(b)[0]=='ACCEPT_ABSOLUTE_ELEVATION'
 for prop,value,reason in [('source_hash_present',False,'SOURCE_HASH_MISSING'),('series_matches',False,'SERIES_MISMATCH'),('datum_frame_compatible',False,'DATUM_INCOMPATIBLE'),('known_at','UNKNOWN','EVIDENCE_TIME_UNKNOWN'),('known_at','2025-05-03','EVIDENCE_FUTURE'),('requested_reference','37.20_NAVD88','STALE_REFERENCE_VERSION')]:
  c=dict(b);c[prop]=value;assert g2(c)==('DEFER',[reason]),(prop,g2(c))
 c=dict(b);c['event_status']='FAULT';assert g2(c)==('DEFER',['INSTRUMENT_FAULT'])
 c=dict(b);c['has_original_stage']=False;assert g2(c)==('DEFER',['NO_INDEPENDENT_TRUTH'])
 print('PRE-SCORING TESTS PASS: 35 RDF parity checks + 8 counterfactual guard checks')

def check_rdf_shape_subset(g):
 # Structural cardinality / datatype checks, NOT a W3C SHACL processor.
 errors=[]
 for d in cases:
  t=URIRef('urn:p4:task:'+d['task_id']);e=g.value(t,EX.evidence)
  for key in ('claim_scope','intent','source_hash_present','series_matches','unit_matches','datum_frame_compatible','known_at','as_of_time','requested_reference','applicable_reference'):
   vals=list(g.objects(e,EX[key]))
   if len(vals)!=1:errors.append((d['task_id'],key,'cardinality '+str(len(vals))))
  sources=list(g.objects(e,PROV.wasDerivedFrom))
  if len(sources)!=len(d['source_ids']):errors.append((d['task_id'],'prov:wasDerivedFrom','source count'))
 return errors

def main():
 # Only methodological features enter functions; expected outcomes loaded later in separate scoring script.
 graph=build_graph(cases)
 (OUT/'rdf_evidence_graph.ttl').write_text(graph.serialize(format='turtle'),encoding='utf8')
 # Reparse serialized graph so G3 does not directly consume in-memory input objects.
 rdf_copy=Graph();rdf_copy.parse(OUT/'rdf_evidence_graph.ttl',format='turtle')
 assert len(graph)==len(rdf_copy)
 structural_errors=check_rdf_shape_subset(rdf_copy)
 assert not structural_errors,structural_errors
 self_test(rdf_copy)
 # Five warm-state timings, rotating order, only first run predictions retained; timings independent.
 gates={'G0':g0,'G1':g1,'G2':g2,'G3':lambda d:semantic_gate(rdf_copy,d['task_id'])}
 outputs=[]; timings=[]
 for repeat in range(5):
  order=['G0','G1','G2','G3'];order=order[repeat%4:]+order[:repeat%4]
  for gate in order:
   tracemalloc.start()
   for d in cases:
    t=time.perf_counter_ns(); dec,reason=gates[gate](d); dt=(time.perf_counter_ns()-t)/1e6
    result=make_output(d,gate,dec,reason,dt)
    jsonschema.validate(result,schema)
    if repeat==0:outputs.append(result)
    timings.append({'repeat':repeat+1,'gate':gate,'task_id':d['task_id'],'runtime_ms':dt,'execution_order':','.join(order)})
   peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
   timings[-1]['sampled_peak_python_allocation_bytes']=peak
 assert len(outputs)==140 and len(timings)==700
 output_path=OUT/'case_level_decisions.jsonl'
 with open(output_path,'w',encoding='utf8') as f:
  for o in sorted(outputs,key=lambda x:(x['task_id'],x['gate'])):f.write(json.dumps(o,ensure_ascii=False)+'\n')
 with open(OUT/'case_level_decisions.csv','w',newline='',encoding='utf8') as f:
  field=['task_id','gate','claim_scope','decision','reason_codes','used_source_ids','reference_version','evidence_valid_at','evidence_known_at','runtime_ms','error_if_any']
  w=csv.DictWriter(f,fieldnames=field);w.writeheader()
  for o in sorted(outputs,key=lambda x:(x['task_id'],x['gate'])):
   r={k:o[k] for k in field};r['reason_codes']=';'.join(r['reason_codes']);r['used_source_ids']=';'.join(r['used_source_ids']);w.writerow(r)
 with open(OUT/'timing_repeats.csv','w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(timings[0])+['sampled_peak_python_allocation_bytes']);w.writeheader();w.writerows(timings)
 shapeinfo={'rdf_triples':len(rdf_copy),'rdf_syntax':'Turtle, RDFLib','source_predicates':['prov:wasDerivedFrom','sosa:Observation','PROV Entity'],'subset_cardinality_errors':len(structural_errors),'shacl_engine':'NOT_RUN_PYSHACL_UNAVAILABLE','not_standards_complete':True,'reason_codes_validated':True,'schema':'frozen_decision_output_schema_v1.json'}
 (OUT/'semantic_validation_status.json').write_text(json.dumps(shapeinfo,indent=2)+'\n')
 # No G2/G3 disagreement by choice of same evidence, but separate processing and rule implementations.
 with open(OUT/'environment.json','w') as f:json.dump({'python':sys.version,'platform':platform.platform(),'rdflib':rdflib.__version__,'jsonschema':jsonschema.__version__ if hasattr(jsonschema,'__version__') else 'available','fixed_seed':'None - deterministic','warm_repeats':5,'methods':'G0 numeric-only, G1 static procedural, G2 temporal procedural, G3 RDF graph + independent policy evaluation (NO full pySHACL)'},f,indent=2)
 print('SCORED:',len(outputs),'machine-schema validated decisions for 35 tasks x 4 gates; 5 warmed timing rounds')
 print('RDF TRIPLES:',len(rdf_copy),'local cardinality constraints PASS; full SHACL NOT RUN')
 print('RAW CASE DECISIONS:')
 for d in cases:
  print(d['task_id'],*(gates[g](d)[0] for g in ['G0','G1','G2','G3']))
if __name__=='__main__':main()
