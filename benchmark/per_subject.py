#!/usr/bin/env python3
"""
Per-subject agreement for an Affective Lab benchmark run.

benchmark.py pools the windows of every subject. With many subjects, pooled
CCC and ρ partly measure how well the tools agree on which person has higher
values, not how well they follow changes within one person. This script reads
the windows_*.csv files of a finished run, computes the same agreement
statistics within each subject, and summarises them across subjects as
median [IQR].

Usage:
  python benchmark/per_subject.py benchmark/results/<run>

Writes into the run folder:
  agreement_by_subject.csv   one row per subject × comparison × metric
  per_subject.md             median [IQR] across subjects, and a per-subject CCC table
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchmark import COMPARISONS, METRIC_LABELS, agreement, fmt  # noqa: E402

MIN_WINDOWS = 5   # a subject needs at least this many paired windows to be scored


def by_subject(run_dir):
    rows = []
    for table, test, ref, metrics, comp in COMPARISONS:
        path = run_dir / f'windows_{table}.csv'
        if not path.exists():
            continue
        df = pd.read_csv(path)
        for subj, g in df.groupby('subject', sort=False):
            for m in metrics:
                a, b = f'{test}__{m}', f'{ref}__{m}'
                if a not in g or b not in g:
                    continue
                row = {'subject': subj, 'comparison': comp, 'metric': m}
                row.update(agreement(g[a], g[b]))
                rows.append(row)
    return pd.DataFrame(rows)


def med_iqr(x):
    x = pd.Series(x, dtype=float).dropna()
    if x.empty:
        return '–'
    q1, q2, q3 = np.percentile(x, [25, 50, 75])
    return f'{q2:.2f} [{q1:.2f}, {q3:.2f}]'


def write_md(path, res):
    lines = ['# Per-subject agreement', '',
             f'Statistics are computed within each subject (at least {MIN_WINDOWS} paired windows), '
             'then summarised across subjects as median [interquartile range]. '
             'Pooled results over all windows are in summary.md.', '',
             'CCC within one subject can be low even when tools agree well, if that subject\'s '
             'values hardly change (little variance to agree on). Read it together with MAE %.', '']
    ok = res[res.n >= MIN_WINDOWS]
    for comp, g in ok.groupby('comparison', sort=False):
        lines += [f'## {comp}', '',
                  '| Metric | Subjects | Spearman ρ | CCC | MAE % |', '|---|---|---|---|---|']
        for m, gm in g.groupby('metric', sort=False):
            lines.append(f'| {METRIC_LABELS.get(m, m)} | {gm.subject.nunique()} | {med_iqr(gm.rho)} | '
                         f'{med_iqr(gm.ccc)} | {med_iqr(gm.mae_pct)} |')
        lines.append('')
    # One CCC table per comparison: subjects × metrics
    lines += ['## CCC for each subject', '']
    for comp, g in ok.groupby('comparison', sort=False):
        piv = g.pivot_table(index='subject', columns='metric', values='ccc', sort=False)
        cols = [m for m in g.metric.unique() if m in piv]
        lines += [f'### {comp}', '',
                  '| Subject | ' + ' | '.join(METRIC_LABELS.get(m, m) for m in cols) + ' |',
                  '|---|' + '---|' * len(cols)]
        for subj, r in piv.iterrows():
            lines.append(f'| {subj} | ' + ' | '.join(fmt(r[m], 2) for m in cols) + ' |')
        lines.append('')
    Path(path).write_text('\n'.join(lines))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    run_dir = Path(sys.argv[1])
    res = by_subject(run_dir)
    if res.empty:
        sys.exit(f'No windows_*.csv files with a subject column in {run_dir}')
    res.to_csv(run_dir / 'agreement_by_subject.csv', index=False)
    write_md(run_dir / 'per_subject.md', res)
    print(f'Wrote {run_dir / "per_subject.md"}')


if __name__ == '__main__':
    main()
