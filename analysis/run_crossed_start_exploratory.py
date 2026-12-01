#!/usr/bin/env python3
"""Independent, read-only replay of frozen Phase 20 May 2025 masked-gap experiment.

Inputs: original Phase 20 acquisition archive and frozen Phase 18/19 source/config.
Does NOT reconstruct Phase 21 post-hoc quantile calibration or novel estimators.
"""
import csv
import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / 'phase20_output'
FROZEN = DATA / 'frozen_inputs'
OUT = HERE / 'crossed_results'
OUT.mkdir(exist_ok=True)


def hexdigest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_source():
    spec = importlib.util.spec_from_file_location('p4_phase18_frozen', FROZEN / 'phase18_frozen_reconstruction_source.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    config = json.loads((DATA / 'FROZEN_CONFIG.json').read_text())
    manifest = json.loads((DATA / 'acquisition_manifest.json').read_text())
    checks = pd.read_csv(DATA / 'file_checksums.csv').set_index('file')
    assert manifest['status'] == 'COMPLETE' and not manifest.get('warnings')
    assert len(manifest['entries']) == 26 and len(checks) == 26

    frozen_audit = []
    for fname, expected in sorted(config['frozen_input_sha256'].items()):
        actual = hexdigest(FROZEN / fname)
        frozen_audit.append({'kind': 'frozen', 'file': fname, 'bytes': (FROZEN / fname).stat().st_size,
                             'sha256': actual, 'verified': actual == expected})
    assert all(x['verified'] for x in frozen_audit), 'Frozen configurations were changed'

    raw_audit = []
    records = []
    for e in manifest['entries']:
        fp = DATA / e['file']
        hh = hexdigest(fp)
        verified = (hh == e['sha256'] == checks.at[e['file'], 'sha256'] and
                    fp.stat().st_size == int(e['bytes']) == int(checks.at[e['file'], 'bytes']))
        raw_audit.append({'kind': 'source', 'file': e['file'], 'bytes': fp.stat().st_size,
                          'sha256': hh, 'verified': verified})
        if not verified:
            raise ValueError('Source digest mismatch: ' + e['file'])
        doc = json.loads(fp.read_text())
        if e['kind'] == 'observations':
            assert len(doc['data']) == int(e['item_count'])
            for j, row in enumerate(doc['data']):
                # NOAA flag 0,1,0,0: accepted for acquisition but excluded by original QA rules.
                qc_ok = row.get('q') == 'v' and row.get('f') == '0,0,0,0'
                if row.get('v') in (None, ''):
                    qc_ok = False
                if not qc_ok:
                    continue
                t = pd.to_datetime(row['t'], utc=True)
                records.append({'provider':'NOAA','station':e['station'], 'series':f"NOAA|{e['station']}",
                                'timestamp':t, 'value':float(row['v']), 'unit':'m',
                                'reference':f"NOAA:{e['station']}:MSL", 'quality':row['q'],
                                'record_id':f"NOAA:{e['station']}:{t.isoformat()}",
                                'source_file':e['file'], 'source_sha':hh, 'source_url':e['url'],
                                'source_row_index':j})
        elif e['kind'] == 'continuous':
            assert len(doc['features']) == int(e['item_count'])
            for j, ft in enumerate(doc['features']):
                row = ft['properties']
                assert row['parameter_code'] == '00065' and row['monitoring_location_id'] == e['station']
                if row['approval_status'] != 'Approved':
                    continue
                assert row['unit_of_measure'] == 'ft'
                t = pd.to_datetime(row['time'], utc=True)
                records.append({'provider':'USGS','station':e['station'],
                                'series':f"USGS|{e['station']}|{row['time_series_id']}",
                                'timestamp':t, 'value':float(row['value']), 'unit':'ft',
                                'reference':f"USGS:{e['station']}:LOCAL_GAGE_ZERO",
                                'quality':row['approval_status'],'record_id':ft['id'],
                                'source_file':e['file'],'source_sha':hh,'source_url':e['url'],
                                'source_row_index':j})
    df = pd.DataFrame.from_records(records).sort_values(['series', 'timestamp']).reset_index(drop=True)
    assert len(df) == 27241, f'Usable source records: {len(df)}'
    assert df.record_id.is_unique and not df.duplicated(['series','timestamp']).any()

    methods = pd.read_csv(FROZEN / 'phase18_model_selection.csv')
    iqrs = pd.read_csv(FROZEN / 'phase18_series_profiles.csv')
    quant = pd.read_csv(FROZEN / 'phase19_interval_quantiles.csv')
    chosen = {(r.series, int(r.gap_minutes)):r.chosen_method for r in methods.itertuples()}
    iqr_lookup = {r.series:float(r.training_iqr) for r in iqrs.itertuples()}
    q_lookup = {(r.series, int(r.gap_minutes)):float(r.q_phase19_station) for r in quant.itertuples()}
    frozen_predict = load_source()
    all_rows=[]
    exclusions=[]
    invariant_checks=[]

    for s, frame in df.groupby('series', sort=True):
        frame = frame.sort_values('timestamp').reset_index(drop=True)
        step = 6 if s.startswith('NOAA|') else 15
        timestamps = frame['timestamp']
        step_td = pd.Timedelta(minutes=step)
        position = dict(zip(timestamps, range(len(frame))))
        y = frame.value.to_numpy(float)
        diffs = timestamps.diff().dt.total_seconds().div(60)
        seg = (diffs.isna() | diffs.ne(step)).cumsum().to_numpy()
        iqr = iqr_lookup[s]
        for date in pd.date_range(config['source_interval_utc_start'], config['source_interval_utc_end'], tz='UTC'):
            for gap in config['gap_minutes']:
                length = gap // step
                for start_label in ('02:00:00', '07:00:00', '12:00:00', '17:00:00'):
                    hh,mm,ss = map(int, start_label.split(':'))
                    t0 = date + pd.Timedelta(hours=hh,minutes=mm,seconds=ss)
                    required = [t0 + k*step_td for k in range(-4, length+4)]
                    missing = [x for x in required if x not in position]
                    cid = f'{s}|{date.date()}|{gap}|{start_label}'
                    if missing:
                        exclusions.append({'case_id':cid,'series':s,'gap_minutes':gap,
                                           'reason':'missing_or_QA_excluded_context_or_target',
                                           'unavailable_required_slots':len(missing),
                                           'first_unavailable_timestamp':str(missing[0])})
                        continue
                    start = position[t0]
                    stop = start + length
                    if (any(position[t] != start + k for k, t in enumerate(required[4:4+length])) or
                            seg[start-4] != seg[stop+3]):
                        exclusions.append({'case_id':cid,'series':s,'gap_minutes':gap,
                                           'reason':'discontinuous_series','unavailable_required_slots':0,
                                           'first_unavailable_timestamp':''})
                        continue
                    assert (s,gap) in chosen and (s,gap) in q_lookup
                    truth = y[start:stop].copy()
                    visible_scale = float(frozen_predict.scale_from_visible(y,start,length,iqr))
                    halfwidth = visible_scale*q_lookup[(s,gap)]
                    preds = {}
                    for method in ('persistence','linear','pchip','harmonic'):
                        pred = frozen_predict.predict(y,seg,start,length,step,method,bounds=(0,len(y)))
                        errs = np.abs(truth-pred)
                        preds[method] = pred
                        all_rows.append({
                            'case_id':cid,'series':s,'provider':frame.provider.iloc[0],
                            'station':frame.station.iloc[0], 'gap_minutes':gap,
                            'gap_samples':length,'timestamp_start':t0.isoformat(),
                            'method':method,'chosen_method':chosen[(s,gap)],
                            'mae':float(np.mean(errs)), 'rmse':float(np.sqrt(np.mean(errs**2))),
                            'max_abs_error':float(np.max(errs)), 'normalized_mae':float(np.mean(errs)/iqr),
                            'iqr_training':iqr,'visible_scale':visible_scale,
                            'calibration_quantile':q_lookup[(s,gap)],
                            'halfwidth':halfwidth,'normalized_halfwidth':halfwidth/iqr,
                            'covered_whole_gap':bool(np.max(errs) <= halfwidth + 1e-12),
                            'accepted_primary_gate':bool(halfwidth/iqr <= config['old_legacy_risk_threshold_fraction_frozen_training_iqr']),
                            'unit':frame.unit.iloc[0],'reference':frame.reference.iloc[0],
                            'left_record_id':frame.record_id.iloc[start-1],
                            'right_record_id':frame.record_id.iloc[stop],
                            'left_sha256':frame.source_sha.iloc[start-1],
                            'right_sha256':frame.source_sha.iloc[stop],
                            'hidden_record_count':len(truth),
                        })
                    # hidden-target invariance for a predetermined subset of cases
                    if gap == 180 and date.day in (1,15,30):
                        yy=y.copy(); yy[start:stop] += 10000
                        m=chosen[(s,gap)]
                        new = frozen_predict.predict(yy,seg,start,length,step,m,bounds=(0,len(y)))
                        invariant_checks.append({'case_id':cid,'method':m,'unchanged_prediction':bool(np.allclose(new,preds[m],rtol=0,atol=1e-10))})
    cases = pd.DataFrame.from_records(all_rows)
    excl = pd.DataFrame.from_records(exclusions)
    adaptive = cases[cases.method.eq(cases.chosen_method)].copy()
    if len(adaptive) < 2000:raise AssertionError(f'Expected many crossed cases, got {len(adaptive)}')
    assert len(adaptive) + len(excl) == 2400
    assert len(cases) == 4*len(adaptive) and all(x['unchanged_prediction'] for x in invariant_checks)

    summary = {}
    for name, g in cases.groupby('method'):
        summary[name] = {'windows':len(g), 'mean_normalized_mae':float(g.normalized_mae.mean()),
                         'mean_max_absolute_error_in_original_units_NOT_COMPARABLE':None}
    summary['adaptive'] = {
        'windows':len(adaptive),
        'mean_normalized_mae':float(adaptive.normalized_mae.mean()),
        'whole_gap_covered':int(adaptive.covered_whole_gap.sum()),
        'coverage_percent':float(adaptive.covered_whole_gap.mean()*100),
        'accepted':int(adaptive.accepted_primary_gate.sum()),
        'accepted_percent':float(adaptive.accepted_primary_gate.mean()*100),
        'accepted_over_tolerance':int(sum(
            r.max_abs_error > (0.05 if r.provider=='NOAA' else 0.1)
            for r in adaptive[adaptive.accepted_primary_gate].itertuples())),
    }
    summary['archive']={'raw_source_files':len(raw_audit),'verified_raw_files':sum(x['verified'] for x in raw_audit),
                        'verified_frozen_inputs':sum(x['verified'] for x in frozen_audit),
                        'raw_observations':27242,'usable_observations':len(df),
                        'eligible_windows':len(adaptive),'excluded_windows':len(excl),
                        'hidden_target_invariance_tests':len(invariant_checks),
                        'hidden_target_invariance_passed':sum(v['unchanged_prediction'] for v in invariant_checks)}
    by_station = adaptive.groupby(['station']).agg(eligible=('case_id','count'),
         normalized_mae=('normalized_mae','mean'),covered=('covered_whole_gap','sum'),
         accepted=('accepted_primary_gate','sum')).reset_index()
    by_duration=adaptive.groupby('gap_minutes').agg(eligible=('case_id','count'),
         normalized_mae=('normalized_mae','mean'),covered=('covered_whole_gap','sum'),
         accepted=('accepted_primary_gate','sum')).reset_index()
    pd.DataFrame(raw_audit+frozen_audit).to_csv(OUT/'verified_input_hashes.csv',index=False)
    cases.to_csv(OUT/'phase20_all_methods.csv',index=False,float_format='%.12g')
    adaptive.to_csv(OUT/'phase20_frozen_adaptive.csv',index=False,float_format='%.12g')
    excl.to_csv(OUT/'phase20_excluded_windows.csv',index=False)
    by_station.to_csv(OUT/'phase20_by_station.csv',index=False)
    by_duration.to_csv(OUT/'phase20_by_duration.csv',index=False)
    pd.DataFrame(invariant_checks).to_csv(OUT/'hidden_target_invariance_checks.csv',index=False)
    (OUT/'replay_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('SUMMARY',json.dumps(summary,indent=2))
    print('BY STATION\n',by_station.to_string(index=False))
    print('BY DURATION\n',by_duration.to_string(index=False))
    print('EXCLUSIONS',Counter(excl.series))
    return summary

if __name__=='__main__':
    main()
