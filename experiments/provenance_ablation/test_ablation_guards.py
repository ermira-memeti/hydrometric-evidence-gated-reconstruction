"""Standalone sanity and adversarial checks for the Step1E source-aware ablation."""
import csv
import json
import math
from pathlib import Path
from rdflib import Graph
import run_phase20_provenance_ablation as p
root=Path(__file__).resolve().parent
rows=list(csv.DictReader((root/'inputs/phase20_frozen_adaptive.csv').open()))
registry,_,integrity=p.original_records()
assert len(rows)==576 and len(integrity)==26
shape=Graph().parse(root/'inputs/phase20_ablation_shapes.ttl')
for x in (rows[0],rows[170],rows[-1]):
    c=p.candidate_base(x)
    assert p.check_procedural(c,registry),c['case_id']
    g,u=p.build_graph(c,registry)
    assert p.small_shacl_subset(g,shape)
    assert p.check_rdf_with_reference(g,u,c,registry)
    attack=[]
    z=dict(c);z['right_sha256']='a'*64;attack.append(z)
    z=dict(c);z['right_record_id']='NOT_A_REAL_RECORD';attack.append(z)
    z=dict(c);z['timestamp_start']='2024-01-01T00:00:00+00:00';attack.append(z)
    z=dict(c);z['unit']='m' if c['unit']=='ft' else 'ft';attack.append(z)
    z=dict(c);z['reference']='';attack.append(z)
    for z in attack:
        assert not p.check_procedural(z,registry),('missed procedural attack',z)
        g,u=p.build_graph(z,registry)
        assert not (p.small_shacl_subset(g,shape) and p.check_rdf_with_reference(g,u,z,registry)),('missed RDF attack',z)
result=json.loads((root/'results/results_summary.json').read_text())
assert result['status']=='PASSED'
assert result['methods']['numeric_only']['correct']==576
assert result['methods']['rdf_structural_only']['correct']==1152
assert result['methods']['procedural']['correct']==2304
assert result['methods']['rdf_full_local']['correct']==2304
assert result['method_disagreements']==0
print('Adversarial guard tests: PASS (3 clean base cases, 15 additional faults, 2304 benchmark decisions).')
