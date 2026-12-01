#!/usr/bin/env python3
"""Independent, source-linked Phase 20 constructed metadata ablation.

NOTE: This is a reconstruction of the reported *design* using the original archived
May 2025 data, NOT a bytewise replication of the absent Phase 21 ablation script.
The faults are deliberately constructed and are NOT certified sensor anomalies.
RDF structural tests below implement only a SHACL Core subset; pySHACL external
standards validation is a separate optional test and is NOT claimed here.
"""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, XSD

HERE = Path(__file__).resolve().parent
IN = HERE/'inputs'
OUT = HERE/'results'
OUT.mkdir(exist_ok=True)
SOSA = Namespace('http://www.w3.org/ns/sosa/')
PROV = Namespace('http://www.w3.org/ns/prov#')
SH = Namespace('http://www.w3.org/ns/shacl#')
EX = Namespace('https://example.org/paper4/phase20-ablation/')
SHAPES = IN/'phase20_ablation_shapes.ttl'
FIELDS=['case_id','scenario','expected','numeric_only','procedural','rdf_structural_only','rdf_full_local','structural_conforms','source_verification','provider','station']


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def iso(s):return pd.to_datetime(s,utc=True).isoformat()


def original_records():
    manifest=json.loads((IN/'acquisition_manifest.json').read_text())
    assert manifest['status']=='COMPLETE'
    all_by_id={}
    integrity=[]
    file_provenance={}
    for e in manifest['entries']:
        fp=IN/e['file']
        digest=sha(fp)
        good=(digest==e['sha256'] and fp.stat().st_size==e['bytes'])
        integrity.append({'path':e['file'],'sha256':digest,'declared':e['sha256'],'verified':good})
        if not good:raise AssertionError('Source mismatch: '+str(fp))
        file_provenance[e['file']]={'sha':digest,'station':e['station'],'provider':e['provider'],'url':e['url']}
        if e['kind'] not in ('observations','continuous'):continue
        dat=json.loads(fp.read_text(encoding='utf-8'))
        if e['kind']=='observations':
            assert e['provider']=='NOAA'
            for row in dat['data']:
                rid=f"NOAA:{e['station']}:{iso(row['t'])}"
                rec={'record_id':rid,'provider':'NOAA','station':e['station'],'series':f"NOAA|{e['station']}",
                     'time':iso(row['t']), 'value':row.get('v'), 'unit':'m', 'reference':f"NOAA:{e['station']}:MSL",
                     'quantity':'tidal_water_level','file':e['file'],'sha':digest,'url':e['url']}
                assert rid not in all_by_id,(e['file'],rid)
                all_by_id[rid]=rec
        else:
            assert e['provider']=='USGS'
            for feature in dat['features']:
                row=feature['properties']; rid=feature['id'];station=row['monitoring_location_id']
                assert station==e['station']
                rec={'record_id':rid,'provider':'USGS','station':station,
                     'series':f"USGS|{station}|{row['time_series_id']}",
                     'time':iso(row['time']),'value':row.get('value'), 'unit':row.get('unit_of_measure'),
                     'reference':f"USGS:{station}:LOCAL_GAGE_ZERO",'quantity':row['parameter_code'],
                     'file':e['file'],'sha':digest,'url':e['url']}
                assert rid not in all_by_id,('duplicate USGS id',rid)
                all_by_id[rid]=rec
    assert len(integrity)==26 and all(x['verified'] for x in integrity)
    with (OUT/'verified_source_manifest.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['path','sha256','declared','verified']);w.writeheader();w.writerows(integrity)
    return all_by_id, file_provenance, integrity


def candidate_base(r):
    return {key:r[key] for key in ('case_id','series','provider','station','gap_minutes','gap_samples','timestamp_start',
                                  'unit','reference','left_record_id','right_record_id','left_sha256','right_sha256',
                                  'normalized_mae')}


def variants(r):
    c=candidate_base(r)
    yield 'BASE',dict(c),'ALLOW'
    q=dict(c);q['left_sha256']='';yield 'MISSING_SOURCE_HASH',q,'DEFER'
    q=dict(c);q['series']='wrong-series-identity';yield 'WRONG_MEASUREMENT_SERIES',q,'DEFER'
    q=dict(c);q['reference']=('NAVD88_UNJUSTIFIED' if q['provider']=='NOAA' else 'MSL_UNJUSTIFIED')
    yield 'INCOMPATIBLE_VERTICAL_REFERENCE',q,'DEFER'


def expected_reference(c):
    return (f"NOAA:{c['station']}:MSL" if c['provider']=='NOAA'
            else f"USGS:{c['station']}:LOCAL_GAGE_ZERO")


def check_procedural(c, registry):
    try:
        if c['provider'] not in ('NOAA','USGS'):return False
        if c['reference']!=expected_reference(c):return False
        if not c['left_sha256'] or not c['right_sha256']:return False
        if c['unit'] != ('m' if c['provider']=='NOAA' else 'ft'):return False
        start=pd.to_datetime(c['timestamp_start'],utc=True)
        duration=int(c['gap_minutes']);samples=int(c['gap_samples'])
        step=6 if c['provider']=='NOAA' else 15
        if samples*step!=duration:return False
        for side, when in [('left',start-pd.Timedelta(minutes=step)),
                          ('right',start+pd.Timedelta(minutes=duration))]:
            obs=registry.get(c[side+'_record_id'])
            if obs is None:return False
            if obs['time']!=iso(when):return False
            if c['provider']!=obs['provider'] or c['station']!=obs['station']:return False
            if c['series']!=obs['series']:return False
            if c['reference']!=obs['reference']:return False
            if c['unit']!=obs['unit']:return False
            if c[side+'_sha256']!=obs['sha']:return False
            if obs['quantity'] not in ('tidal_water_level','00065'):return False
        return True
    except (ValueError,TypeError,KeyError):
        return False


def build_graph(c,registry):
    g=Graph();g.bind('sosa',SOSA);g.bind('prov',PROV);g.bind('ex',EX)
    derived=EX['reconstruction/'+quote(c['case_id'],safe='')]
    g.add((derived,RDF.type,EX.Reconstruction))
    for side in ('left','right'):
        rid=c[side+'_record_id'];obs=registry.get(rid)
        if obs is None:continue
        o=EX['observation/'+quote(rid,safe='')]
        g.add((derived,PROV.wasDerivedFrom,o))
        g.add((o,RDF.type,SOSA.Observation))
        g.add((o,EX.recordKey,Literal(rid)))
        g.add((o,EX.provider,Literal(c['provider'])))
        g.add((o,EX.stationId,Literal(c['station'])))
        g.add((o,EX.seriesId,Literal(c['series'])))
        g.add((o,EX.verticalReference,Literal(c['reference'])))
        g.add((o,EX.observedQuantity,Literal(obs['quantity'])))
        g.add((o,EX.unitCode,Literal(c['unit'])))
        g.add((o,SOSA.resultTime,Literal(obs['time'],datatype=XSD.dateTime)))
        try:val=float(obs['value'])
        except (ValueError,TypeError):val=float('nan')
        if math.isfinite(val):g.add((o,SOSA.hasSimpleResult,Literal(val,datatype=XSD.double)))
        src=EX['source/'+quote(str(obs['file']),safe='')]
        g.add((o,PROV.wasDerivedFrom,src))
        if c[side+'_sha256']:g.add((o,EX.sourceSha,Literal(c[side+'_sha256'])))
        g.add((o,EX.sourceUrl,Literal(obs['url'])))
        g.add((o,EX.sourceFile,Literal(obs['file'])))
    return g,derived


def small_shacl_subset(graph,shapes):
    """Local SHACL subset: sh:targetClass, sh:minCount, sh:datatype only.
    This is NOT third-party standards conformance.
    """
    for shape in shapes.subjects(RDF.type,SH.NodeShape):
        klass=shapes.value(shape,SH.targetClass)
        if klass is None:continue
        for node in graph.subjects(RDF.type,klass):
            for prop in shapes.objects(shape,SH.property):
                path=shapes.value(prop,SH.path)
                values=list(graph.objects(node,path))
                minimum=shapes.value(prop,SH.minCount)
                if minimum is not None and len(values)<int(minimum):return False
                datatype=shapes.value(prop,SH.datatype)
                if datatype is not None and any(not isinstance(v,Literal) or v.datatype!=datatype for v in values):return False
    return True


def check_rdf_with_reference(g,root,c,registry):
    """Independent graph-facing extraction and source comparison; no procedural call."""
    expected_left=c['left_record_id'];expected_right=c['right_record_id']
    derived=set(str(x) for x in g.objects(root,PROV.wasDerivedFrom))
    target={str(EX['observation/'+quote(rid,safe='')]) for rid in (expected_left,expected_right)}
    if derived!=target or len(target)!=2:return False
    start=pd.to_datetime(c['timestamp_start'],utc=True); duration=int(c['gap_minutes'])
    step=6 if c['provider']=='NOAA' else 15
    if int(c['gap_samples'])*step!=duration:return False
    expected_times={expected_left:iso(start-pd.Timedelta(minutes=step)),
                    expected_right:iso(start+pd.Timedelta(minutes=duration))}
    for rid in (expected_left,expected_right):
        obs=registry.get(rid)
        if obs is None:return False
        node=EX['observation/'+quote(rid,safe='')]
        exp={EX.recordKey:rid,EX.provider:obs['provider'],EX.stationId:obs['station'],EX.seriesId:obs['series'],
             EX.verticalReference:obs['reference'],EX.observedQuantity:obs['quantity'],EX.unitCode:obs['unit'],
             EX.sourceSha:obs['sha'],EX.sourceUrl:obs['url'],EX.sourceFile:obs['file']}
        for pred,val in exp.items():
            if str(g.value(node,pred))!=str(val):return False
        if str(g.value(node,SOSA.resultTime)).replace('Z','+00:00')!=expected_times[rid]:return False
        try:
            if not math.isclose(float(g.value(node,SOSA.hasSimpleResult)),float(obs['value']),abs_tol=1e-12):return False
        except (TypeError,ValueError):return False
        link=EX['source/'+quote(str(obs['file']),safe='')]
        if (node,PROV.wasDerivedFrom,link) not in g:return False
    return True


def main():
    original=list(csv.DictReader((IN/'phase20_frozen_adaptive.csv').open()))
    assert len(original)==576 and len({r['case_id'] for r in original})==576
    registry,files,checks=original_records()
    shape=Graph().parse(SHAPES)
    output=[];baseline_fail=[];samples={}
    for base in original:
        for name,c,expect in variants(base):
            numeric_only=True  # intentionally permissive target-blind ALLOW-ALL control; NOT a numerical accuracy assessment
            procedural=check_procedural(c,registry)
            g,root=build_graph(c,registry)
            structural=small_shacl_subset(g,shape)
            rdffull=structural and check_rdf_with_reference(g,root,c,registry)
            row={'case_id':c['case_id'],'scenario':name,'expected':expect,
                'numeric_only':'ALLOW' if numeric_only else 'DEFER',
                'procedural':'ALLOW' if procedural else 'DEFER',
                'rdf_structural_only':'ALLOW' if structural else 'DEFER',
                'rdf_full_local':'ALLOW' if rdffull else 'DEFER',
                'structural_conforms':structural,'source_verification':'26/26_ARCHIVE_HASHES',
                'provider':c['provider'],'station':c['station']}
            output.append(row)
            if name=='BASE' and not (procedural and rdffull):baseline_fail.append(c['case_id'])
            if c['case_id']==original[0]['case_id'] and name not in samples:
                g.serialize(OUT/(name.lower()+'.ttl'),format='turtle');samples[name]=True
    assert len(output)==2304
    with (OUT/'provenance_ablation_cases.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(output)
    byscenario=[]
    for name in ('BASE','MISSING_SOURCE_HASH','WRONG_MEASUREMENT_SERIES','INCOMPATIBLE_VERTICAL_REFERENCE'):
        rows=[x for x in output if x['scenario']==name]
        byscenario.append({'scenario':name,'n':len(rows),'expected':rows[0]['expected'],
          **{k+'_correct':sum(r[k]==r['expected'] for r in rows) for k in ('numeric_only','procedural','rdf_structural_only','rdf_full_local')},
          **{k+'_allow':sum(r[k]=='ALLOW' for r in rows) for k in ('numeric_only','procedural','rdf_structural_only','rdf_full_local')}})
    with (OUT/'provenance_ablation_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(byscenario[0]));w.writeheader();w.writerows(byscenario)
    metrics={key:{'correct':sum(r[key]==r['expected'] for r in output),'total':len(output),
                  'false_acceptance_constructed':sum(r[key]=='ALLOW' and r['expected']=='DEFER' for r in output),
                  'clean_case_acceptance':sum(r[key]=='ALLOW' and r['expected']=='ALLOW' for r in output)}
        for key in ('numeric_only','procedural','rdf_structural_only','rdf_full_local')}
    result={'status':'PASSED' if not baseline_fail and metrics['procedural']['correct']==len(output) and metrics['rdf_full_local']['correct']==len(output) else 'INCOMPLETE',
            'source_file_hashes_verified':len(checks),'frozen_may2025_cases':len(original),'controlled_mutated_cases':len(output)-len(original),
            'constructed_cases_total':len(output),'methods':metrics,
            'method_disagreements':sum(x['procedural']!=x['rdf_full_local'] for x in output),
            'unexpected_clean_failures':baseline_fail[:40],
            'shacl_engine':'Local SHACL Core subset only. Full third-party pySHACL NOT executed.',
            'standards_conformance':False,
            'interpretation':'Policy-conformance on intentionally corrupted metadata only; neither real sensor fault detection nor physical ground truth. RDF representation provides no demonstrated advantage over equivalent procedural checks.',
            'sha256_source_cases':sha(IN/'phase20_frozen_adaptive.csv')}
    (OUT/'results_summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    assert result['status']=='PASSED',result['unexpected_clean_failures'][:5]

if __name__=='__main__':main()
