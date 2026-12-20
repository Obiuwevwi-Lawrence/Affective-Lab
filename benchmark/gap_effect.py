#!/usr/bin/env python3
"""Effect of gap handling on HRV over whole Empatica E4 recordings.

A user who uploads a whole IBI.csv gets every gap in it. This script
compares, per subject, the difference-based HRV metrics computed from
adjacent beats only (what Affective Lab reports) with the same metrics
computed with intervals joined across gaps (what tools without a beat-time
check report). Beats are cleaned with the app's filter first.

Usage: python3 benchmark/gap_effect.py --data <folder with S*_E4_Data> [--out DIR]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'python'))
import analyze as al  # noqa: E402


def diff_metrics(d):
    nn50 = int(np.sum(np.abs(d) > 50))
    return {'rmssd': float(np.sqrt(np.mean(d ** 2))),
            'pnn50': nn50 / (len(d) + 1) * 100,          # NeuroKit2's denominator
            'sd1': float(np.sqrt(0.5) * np.std(d, ddof=1))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', default=str(ROOT / 'benchmark' / 'results' / 'wesad_all_e4_gaps'))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = []
    for f in sorted(Path(args.data).rglob('IBI.csv')):
        raw = pd.read_csv(f, header=None)
        t = raw.iloc[1:, 0].astype(float).values
        ibi = raw.iloc[1:, 1].astype(float).values * 1000.0
        nn, removed, nt = al.clean_ibi(ibi, t)
        succ = al.successive_mask(nn, nt)
        d = np.diff(nn)
        j, g = diff_metrics(d), diff_metrics(d[succ])
        dur = t[-1] - t[0]
        row = {'subject': f.parent.name.split('_')[0], 'duration_min': dur / 60,
               'beat_coverage': nn.sum() / 1000.0 / dur, 'beats': len(nn),
               'artefacts_removed': removed, 'pairs': len(d),
               'pairs_excluded': int((~succ).sum())}
        for k in j:
            row[f'joined__{k}'] = j[k]
            row[f'adjacent__{k}'] = g[k]
            row[f'change_pct__{k}'] = (g[k] - j[k]) / j[k] * 100
        rows.append(row)

    df = pd.DataFrame(rows)
    df['pairs_excluded_pct'] = df.pairs_excluded / df.pairs * 100
    df.to_csv(out / 'whole_recording_gaps.csv', index=False)

    def mi(s):
        q = s.quantile([0.25, 0.5, 0.75])
        return f'{q[0.5]:.1f} [{q[0.25]:.1f}, {q[0.75]:.1f}]'

    lines = ['# Gap handling on whole E4 recordings', '',
             f'{len(df)} subjects. Values are median [IQR] across subjects.', '',
             f'- Beat coverage: {mi(df.beat_coverage * 100)} % of the recording',
             f'- Neighbouring pairs spanning a gap: {mi(df.pairs_excluded_pct)} %', '',
             '| Metric | Joined across gaps | Adjacent beats only | Change % | Range of change % |',
             '|---|---|---|---|---|']
    for k, lab in (('rmssd', 'RMSSD (ms)'), ('pnn50', 'pNN50 (%)'), ('sd1', 'SD1 (ms)')):
        c = df[f'change_pct__{k}']
        lines.append(f'| {lab} | {mi(df[f"joined__{k}"])} | {mi(df[f"adjacent__{k}"])} | '
                     f'{mi(c)} | {c.min():.1f} to {c.max():.1f} |')
    lines += ['', '## Per subject', '',
              '| Subject | Minutes | Coverage % | Pairs excluded % | RMSSD joined | RMSSD adjacent | Change % |',
              '|---|---|---|---|---|---|---|']
    for _, r in df.iterrows():
        lines.append(f'| {r.subject} | {r.duration_min:.0f} | {r.beat_coverage * 100:.0f} | '
                     f'{r.pairs_excluded_pct:.1f} | {r.joined__rmssd:.1f} | {r.adjacent__rmssd:.1f} | '
                     f'{r.change_pct__rmssd:.1f} |')
    (out / 'summary.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines[:12]))


if __name__ == '__main__':
    main()
