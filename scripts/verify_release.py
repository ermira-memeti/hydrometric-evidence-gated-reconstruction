#!/usr/bin/env python3
"""Verify SHA-256 checksums for this public-release payload; not physical data authenticity."""
import csv
import hashlib
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
manifest=BASE/'FILE_SHA256_MANIFEST.csv'
rows=list(csv.DictReader(manifest.open(newline='',encoding='utf8')))
failed=[]
for r in rows:
    p=BASE/r['relative_path']
    if not p.is_file():failed.append((r['relative_path'],'missing'));continue
    got=hashlib.sha256(p.read_bytes()).hexdigest()
    if got!=r['sha256'] or p.stat().st_size!=int(r['bytes']):failed.append((r['relative_path'],'mismatch'))
print('Manifest entries:',len(rows),'Mismatches:',len(failed))
for n,reason in failed[:25]:print('FAIL',n,reason)
if failed:raise SystemExit(1)
print('PASS: all packaged file digests match FILE_SHA256_MANIFEST.csv')
