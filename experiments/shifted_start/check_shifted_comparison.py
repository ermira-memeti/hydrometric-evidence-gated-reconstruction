"""Compare PRIMARY frozen and post-hoc +1-hour schedule; no re-training."""
from pathlib import Path
import pandas as pd, json
HERE=Path(__file__).resolve().parent
pa=pd.read_csv(HERE/'inputs/phase20_frozen_adaptive.csv')
sh=pd.read_csv(HERE/'shifted_replay/verified_results/phase20_frozen_adaptive.csv')
assert pa.case_id.is_unique and sh.case_id.is_unique
cols=['case_id','station','provider','gap_minutes','normalized_mae','covered_whole_gap','accepted_primary_gate','timestamp_start']
m=pa[cols].merge(sh[cols],on='case_id',suffixes=('_original','_shifted'),how='inner',validate='1:1')
assert len(m)<=min(len(pa),len(sh))
m['adaptive_shift_minus_original']=m.normalized_mae_shifted-m.normalized_mae_original
m.to_csv(HERE/'results/shifted_paired_cases.csv',index=False)
summary=pd.DataFrame([{
    'primary_eligible':len(pa), 'shifted_eligible':len(sh),'matched_cases':len(m),
    'primary_full_mean_nmae':pa.normalized_mae.mean(),
    'shifted_full_mean_nmae':sh.normalized_mae.mean(),
    'original_matched_mean_nmae':m.normalized_mae_original.mean(),
    'shifted_matched_mean_nmae':m.normalized_mae_shifted.mean(),
    'paired_mean_shift_minus_original':m.adaptive_shift_minus_original.mean(),
    'original_full_coverage':pa.covered_whole_gap.mean(),
    'shifted_full_coverage':sh.covered_whole_gap.mean(),
    'original_matched_coverage':m.covered_whole_gap_original.mean(),
    'shifted_matched_coverage':m.covered_whole_gap_shifted.mean(),
    'original_full_accept_rate':pa.accepted_primary_gate.mean(),
    'shifted_full_accept_rate':sh.accepted_primary_gate.mean(),
    'original_matched_accept_rate':m.accepted_primary_gate_original.mean(),
    'shifted_matched_accept_rate':m.accepted_primary_gate_shifted.mean()
}])
summary.to_csv(HERE/'results/shifted_comparison_summary.csv',index=False)
print(summary.to_string(index=False))
print('By station paired differences:')
print(m.groupby('station_original').agg(n=('case_id','size'),delta_nmae=('adaptive_shift_minus_original','mean')).to_string())
