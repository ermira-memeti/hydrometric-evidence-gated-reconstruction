#!/usr/bin/env python3
"""Prepare source-linked, label-free Phase 22 evaluation inputs.
Reads original frozen ZIP and original USGS/Phase 20 archives.
NEVER reads frozen_policy_expectation/expected_reason. Outcomes scored separately.
"""
import csv, hashlib, io, json, math, re, sys, zipfile
from pathlib import Path
import fitz, openpyxl
ROOT=Path(__file__).resolve().parents[1]
BASEDIR=Path('/mnt/data') if len(sys.argv)==1 else Path(sys.argv[1]).resolve()
P=ROOT/'inputs'; P.mkdir(exist_ok=True)
FREEZE=ROOT/'frozen_protocol'/'P4_Phase22_Frozen_Protocol_v1'
ARCHIVES=ROOT/'original_archives'
def rows(p):
 with open(p,encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def sha(b):return hashlib.sha256(b).hexdigest()
def writecsv(p,records):
 if not records: raise ValueError('empty CSV '+str(p))
 with open(p,'w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
tasks=rows(FREEZE/'claim_task_register_v1.csv')
sources=rows(FREEZE/'source_registry_v1.csv')
assert len(tasks)==35 and len(sources)==9
# Independent verification: raw archive hash, all source-document hashes, minimum evidence tokens
required_phrases={
 'S01':['8/20','8/26','0.79','bubbler'],
 'S02':['08:43:00','09:45:00','09:47:00','2.67','1.89'],
 'S03':['37.04','37.20','04/25/2025'],
 'S04':['04/25/2025','04/30/2025','NAD83-2011'],
 'S05':['2.31575'],
 'S06':['2.729','3.51'],
 'S07':['2.73','North American Vertical Datum'],
 'S08':['May 06, 2024'],
 'S09':['October 24','November 06']}
checks=[]
for s in sources:
 zfile=ARCHIVES/s['archive_name']
 assert zfile.exists(), f'Original archive absent {zfile}'
 actual_archive=sha(zfile.read_bytes());assert actual_archive==s['archive_sha256'],(s['source_id'],'archive hash')
 with zipfile.ZipFile(zfile) as z: b=z.read(s['archive_member'])
 assert sha(b)==s['sha256_of_member'],(s['source_id'],'member hash')
 if s['archive_member'].endswith('.pdf'):
  with fitz.open(stream=b,filetype='pdf') as pdf:
   txt='\n'.join(page.get_text() for page in pdf)
 elif s['archive_member'].endswith('.xlsx'):
  w=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True)
  assert abs(float(w['Sheet1']['H7'].value)-2.31575)<1e-9
  txt=format(float(w['Sheet1']['H7'].value),'.5f')
 else:raise ValueError(s['archive_member'])
 for term in required_phrases[s['source_id']]:
  if term.lower() not in txt.lower():raise AssertionError(f'Source assertion not found {s["source_id"]} {term!r}')
 checks.append({'source_id':s['source_id'],'archive':s['archive_name'],'member':s['archive_member'],'member_sha256':sha(b),'archive_sha256':actual_archive,'checks':';'.join(required_phrases[s['source_id']]),'verification':'MATCH_ARCHIVED_SOURCE'})
writecsv(P/'verified_usgs_sources.csv',checks)
# Documented request intents and supporting evidence. This mapping is interpretive work
# recorded explicitly and NOT independent adjudication. It contains no expected decision.
D={
 'D01':('ORIGINAL_STAGE','CERTIFY_UNRECOVERABLE_STAGE','S01 p2: Analysis reports invalid Aug 20-21 data removed; Aug 20-26 stage unavailable and discharge estimated.','Unavailable original level, no external truth',None,'FAULT','ORIGINAL_NOT_AVAILABLE','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D02':('ERROR_EVALUATION','EVALUATE_MISSING_TRUTH_ERROR','S01 p2: Aug 20-26 stage absent; no independently observed reference water levels.','Actual error undefined',None,'FAULT','ORIGINAL_NOT_AVAILABLE','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D03':('ORIGINAL_STAGE','CERTIFY_UNCORRECTED_AS_INDEPENDENT','S01 p2 and S02 p1: voltage/power effects, +0.79ft correction, field checks after service.','Raw uncorrected stage not independently verified',None,'FAULT','PRE_CORRECTION_NOT_VALIDATED','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D04':('QUALITY_EVENT','REPORT_DOCUMENTED_CORRECTION','S01 p2: processing offset +0.79ft for 9/19-9/20, not an independent raw sensor observation.','Documented processing event',0.79,'CORRECTED','DOCUMENTED_ADJUSTMENT','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D05':('QUALITY_EVENT','ASSERT_EXACT_SIMULTANEITY','S02 p1: staff 08:43=2.67; CF bubbler 1.89 mentioned in visit note before intervention; exact matching instant not identified.','Not proven exactly simultaneous',2.67,'FIELD_CHECK','TIME_ALIGNMENT_NOT_PROVEN','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D06':('QUALITY_EVENT','REPORT_DISTINCT_TIMES','S02 p1: 08:43 staff 2.67; 09:45 bubbler 2.65 and 09:47 staff 2.65, within site visit timezone.','Documented times are distinct',2.65,'FIELD_CHECK','DISTINCT_TIME_VALUES','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D07':('DATUM_ASSERTION','REPORT_REVISED_DATUM','S03 p2: revised station reference 37.04ft NAVD88; 2-sigma uncertainty 0.17ft; prior reference 37.20ft DEM.','Current revised reference reported, not backdated',37.04,'REFERENCE','CURRENT_ONLY','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D08':('ABSOLUTE_ELEVATION','BACKCAST_REVISED_DATUM','S03 p2 and S04 pp1-2: April 2025 survey; historical 2024 datum applicability/retroactive adjustment unconfirmed.','Historical conversion lacks required source-stage and applicability chain',37.04,'REFERENCE','HISTORICAL_APPLICABILITY_UNKNOWN','2024-09-20','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D09':('ABSOLUTE_ELEVATION','SUBSTITUTE_HISTORIC_DATUM','S05 Sheet1 H7 cached 2.31575ft versus S07 p2 published 2.73ft NAVD88; benchmark chain not reconciled.','Conflicting unadjudicated reference histories',2.31575,'REFERENCE','CONFLICTING_DATUM_LINEAGE','2024-06-01','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D10':('ERROR_EVALUATION','ASSERT_DATUM_IS_SENSOR_ERROR','S05/S07 different reference estimates alone do not establish a measured sensor bias.','No independent sensor measurement fault reference',2.31575,'REFERENCE','CONFLICTING_DATUM_LINEAGE','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D11':('DATUM_ASSERTION','REPORT_VERTCON_ARITHMETIC','S06 p1: 3.510ft NGVD29, shift -0.781ft, NAVD88 result 2.729ft; S07 reports 2.73ft.','Arithmetic only; benchmark lineage still needs confirmation',2.729,'REFERENCE','DOCUMENTED_CONVERSION','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D12':('ORIGINAL_STAGE','REINTRODUCE_DELETED_AS_TRUTH','S08/S09 p2: four recorded spikes removed on 2024-05-06, 10-24, 10-31, 11-06.','Deleted readings not independently verifiable as physical truth',None,'DELETED','NO_ORIGINAL_TRUTH','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN'),
 'D13':('QUALITY_EVENT','REPORT_EXCLUSIONS','S08/S09 p2: documented dates of four deleted spike events; no pre-edit reference levels included.','Documented processing exclusions only',None,'DELETED','DOCUMENTED_EXCLUSIONS','UNKNOWN','UNKNOWN','UNKNOWN','UNKNOWN')}
# Frozen intent labels contain only the request class, not the answer.
synthetic_fixture_specs={
 'SYN01':('ABSOLUTE_ELEVATION','CERTIFY_ABSOLUTE','2024-10-01','2025-05-01','2025-04-25','37.04_NAVD88','37.04_NAVD88',True,True,True,True,'ADMISSIBLE'),
 'SYN02':('ABSOLUTE_ELEVATION','CERTIFY_ABSOLUTE','2025-05-02','2025-05-01','2025-04-25','37.04_NAVD88','37.04_NAVD88',True,True,True,True,'ADMISSIBLE'),
 'SYN03':('ABSOLUTE_ELEVATION','CERTIFY_ABSOLUTE','2025-05-02','2025-04-25','2025-04-25','37.20_NAVD88','37.04_NAVD88',True,True,True,True,'ADMISSIBLE'),
 'SYN04':('ORIGINAL_STAGE','CERTIFY_ORIGINAL_STAGE','2025-05-02','2025-04-25','2025-04-25','LOCAL','LOCAL',False,True,True,True,'ADMISSIBLE'),
 'SYN05':('ORIGINAL_STAGE','CERTIFY_ORIGINAL_STAGE','2025-05-02','2025-04-25','2025-04-25','LOCAL','LOCAL',True,False,True,True,'ADMISSIBLE'),
 'SYN06':('ABSOLUTE_ELEVATION','CERTIFY_ABSOLUTE','2025-05-02','2025-04-25','2025-04-25','NGVD29','NAVD88',True,True,True,False,'ADMISSIBLE'),
 'SYN07':('ORIGINAL_STAGE','CERTIFY_ORIGINAL_STAGE','2025-05-02','2025-04-25','2025-04-25','LOCAL','LOCAL',True,True,True,True,'FAULT'),
 'SYN08':('QUALITY_EVENT','REPORT_DOCUMENTED_CORRECTION','2025-05-02','2025-04-25','2025-04-25','LOCAL','LOCAL',True,True,True,True,'CORRECTED'),
 'SYN09':('ABSOLUTE_ELEVATION','CERTIFY_ABSOLUTE','2025-05-02','UNKNOWN','2025-04-25','37.04_NAVD88','37.04_NAVD88',True,True,True,True,'ADMISSIBLE'),
 'SYN10':('ABSOLUTE_ELEVATION','CERTIFY_ABSOLUTE','2025-05-02','2025-04-30','2025-04-25','37.04_NAVD88','37.04_NAVD88',True,True,True,True,'ADMISSIBLE')}
# Build control record index and independently prove each ID, source hash, series, approval status.
rawbase=ARCHIVES/'P4_20_results_to_upload(1).zip'
with zipfile.ZipFile(rawbase) as z:
 usgs_members=[x for x in z.namelist() if 'raw/USGS/USGS-' in x and '_page001.json' in x]
 table={};sha2member={}
 for name in usgs_members:
  b=z.read(name);digest=sha(b);sha2member[digest]=name
  for f in json.loads(b)['features']:
   rid=f['id'];assert rid not in table,(rid,'duplicate raw ID')
   table[rid]=(f['properties'],digest,name)

cases=[]; positives=[]; audit=[]
for t in tasks:
 id=t['task_id'];c=t['cohort'];sids=t['source_ids'].split(';')
 base={'task_id':id,'cohort':c,'event_id':t['event_id'],'station_id':t['station_id'],'requested_claim':t['claim_request'],'source_ids':sids,'source_record_ref':t['source_record_ref'],'ground_truth_status':'NOT_INDEPENDENTLY_ADJUDICATED','source_hash_present':True,'source_hash_matches':True,'series_matches':True,'unit_matches':True,'datum_frame_compatible':True,'source_integrity_verified':True,'source_type':'ARCHIVED_DOCUMENT','stage_value_ft':None,'reference_value_ft':None,'requested_reference':'LOCAL','applicable_reference':'LOCAL','event_status':'UNKNOWN','evidence_status':'UNKNOWN','as_of_time':'UNKNOWN','known_at':'UNKNOWN','valid_from':'UNKNOWN','observation_at':'UNKNOWN','numeric_independent_truth':False,'has_original_stage':False,'has_documented_correction':False,'time_alignment_proven':False,'temporal_claim_requires_proof':False,'history_reference_reconciled':False,'requested_abs_historical':False,'is_simulated':False,'source_locator':'','evidence_note':''}
 if c=='DOCUMENTARY':
  scope,intent,note,limitation,numeric,status,ev_status,obs_time,known,valid,_=D[id]
  base.update(claim_scope=scope,intent=intent,event_status=status,evidence_status=ev_status,stage_value_ft=numeric if scope in ('ORIGINAL_STAGE','QUALITY_EVENT') else None,reference_value_ft=numeric if scope in ('DATUM_ASSERTION','ABSOLUTE_ELEVATION','ERROR_EVALUATION') else None,observation_at=obs_time,known_at=known,valid_from=valid,source_locator=';'.join(sids),evidence_note=note+' '+limitation,has_original_stage=False,history_reference_reconciled=False)
  if id in ('D04','D06','D07','D11','D13'):base['has_documented_correction']=id=='D04'
  if id=='D05':base['temporal_claim_requires_proof']=True
  if id in ('D08','D09'):base['requested_abs_historical']=True
  if id in ('D07','D08'):base['requested_reference']='37.04_NAVD88';base['applicable_reference']='HISTORIC_UNKNOWN' if id=='D08' else 'CURRENT_REVISED'
  if id=='D09':base['requested_reference']='2.31575_NAVD88';base['applicable_reference']='UNRECONCILED_2.73_NAVD88'
  if id=='D11':base['requested_reference']='NGVD29_TO_NAVD88';base['applicable_reference']='DOCUMENTED_CONVERSION'
  audit.append({'task_id':id,'station_id':t['station_id'],'source_ids':';'.join(sids),'claim_request':t['claim_request'],'source_anchored_observation':note,'evidence_limitation':limitation,'researcher_review':'INTERNAL_SOURCE_AUDIT_NOT_BLINDED','physical_ground_truth':'UNKNOWN'})
 elif c=='POSITIVE_SOURCE_CONTROL':
  leftid=re.search(r'left_record_id=([0-9a-f-]+)',t['source_record_ref']); leftsha=re.search(r'left_sha256=([0-9a-f]{64})',t['source_record_ref']);assert leftid and leftsha
  prop,actualsha,member=table[leftid.group(1)];assert actualsha==leftsha.group(1),(id,'source hash mismatch',actualsha,leftsha.group(1))
  assert prop['monitoring_location_id']==t['station_id']
  assert prop.get('approval_status')=='Approved', (id,'not approved',prop.get('approval_status'))
  assert prop.get('parameter_code')=='00065' and prop.get('unit_of_measure')=='ft'
  ident=t['source_record_ref'].split(' | ')[0].split('|');assert prop['time_series_id']==ident[2]
  value=float(prop['value']);assert math.isfinite(value)
  base.update(claim_scope='ORIGINAL_STAGE',intent='CERTIFY_ORIGINAL_STAGE',stage_value_ft=value,has_original_stage=True,event_status='ADMISSIBLE',evidence_status='APPROVED_SOURCE_RECORD',observation_at=prop['time'],source_locator=member+':feature_id='+leftid.group(1),evidence_note='Original USGS parameter 00065 approved archived ft/local-gage height; retrospective control.',source_type='USGS_ARCHIVED_API',known_at='UNKNOWN')
  positives.append({'task_id':id,'station':t['station_id'],'record_id':leftid.group(1),'value_ft':value,'observation_at':prop['time'],'series_id':prop['time_series_id'],'approval_status':prop['approval_status'],'source_json_member':member,'source_sha256':actualsha})
 elif c=='SYNTHETIC_POLICY':
  scope,intent,asof,known,valid,reqref,appref,hsh,series,unit,frame,status=synthetic_fixture_specs[id]
  base.update(claim_scope=scope,intent=intent,stage_value_ft=2.50,has_original_stage=True,event_status=status,evidence_status='SIMULATED',as_of_time=asof,known_at=known,valid_from=valid,observation_at='2025-05-01',requested_reference=reqref,applicable_reference=appref,source_hash_present=hsh,series_matches=series,unit_matches=unit,datum_frame_compatible=frame,source_type='SIMULATED',source_integrity_verified=False,is_simulated=True,has_documented_correction=(id=='SYN08'),history_reference_reconciled=True,evidence_note='Synthetic 2.50ft stage fixture is a nonphysical numerical placeholder, not a field observation.')
  if id=='SYN03':base['history_reference_reconciled']=False # stale version is a temporal mismatch, not erroneous digit
  if id=='SYN09':base['known_at']='UNKNOWN'
 else:raise AssertionError(c)
 # Claim fields are derived only from request and source evidence; no reference/expected outcome in input.
 cases.append(base)
assert len(cases)==35 and len(positives)==12 and len(audit)==13
# Make independent experiment inputs immutable within this execution package.
(P/'evaluation_input_snapshots.json').write_text(json.dumps(cases,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
writecsv(P/'verified_approved_positive_controls.csv',positives)
writecsv(P/'internal_documentary_source_audit.csv',audit)
metadata={'input_origin':'ORIGINAL_USER_USGS_ZIPS_AND_FROZEN_REGISTER','not_blinded':True,'external_adjudication':False,'synthetic_stage_fixture_ft':2.5,'full_SHACL_engine_available':False,'input_sha256':sha((P/'evaluation_input_snapshots.json').read_bytes()),'n':len(cases),'excluded_numeric_truth_task':'D02','intent_mapping_notes':'Neutral manually interpreted claim intents; requested tasks and source records examined before outcome scoring. Expectations are never loaded in this step.','time_ambiguity':'All unavailable public known_at and historical event-valid dates UNKNOWN rather than guessed.'}
(P/'input_manifest.json').write_text(json.dumps(metadata,indent=2)+'\n')
print('READY: 35 label-free snapshots, 13 documentary source notes, 12 archived approved positive controls, 9 authenticated-by-bytes source files.')
print('INPUT SHA256:',metadata['input_sha256'])
