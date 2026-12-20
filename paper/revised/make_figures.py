#!/usr/bin/env python3
"""Draw the paper's Bland–Altman figure from the saved benchmark windows.

Usage (from the repository root):
  python paper/revised/make_figures.py
Writes paper/revised/figures/bland_altman_eda.pdf
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WINDOWS = ROOT / 'benchmark' / 'results' / 'wesad_all_e4_hrv60' / 'windows_eda.csv'
OUT = Path(__file__).resolve().parent / 'figures' / 'bland_altman_eda.pdf'

PANELS = [('scl_mean', 'Mean SCL (µS)'), ('scr_count', 'SCR count'),
          ('scr_amp_mean', 'Mean SCR amplitude (µS)'), ('scr_rise_mean', 'Mean SCR rise time (s)')]


def main():
    df = pd.read_csv(WINDOWS)
    plt.rcParams.update({'font.size': 7, 'axes.titlesize': 8})
    fig, axes = plt.subplots(1, 4, figsize=(7.16, 1.9))
    for ax, (m, label) in zip(axes, PANELS):
        a = df[f'affective_lab__{m}'].astype(float).values
        b = df[f'biosppy__{m}'].astype(float).values
        ok = np.isfinite(a) & np.isfinite(b)
        mean, diff = (a[ok] + b[ok]) / 2, a[ok] - b[ok]
        bias, sd = diff.mean(), diff.std(ddof=1)
        ax.scatter(mean, diff, s=3, alpha=0.35, color='#3F51B5', linewidths=0)
        ax.axhline(bias, color='#c62828', lw=0.9)
        for y in (bias - 1.96 * sd, bias + 1.96 * sd):
            ax.axhline(y, color='#c62828', lw=0.9, ls='--')
        lo, hi = ax.get_ylim()
        pad = 0.05 * (hi - lo)
        ax.set_ylim(min(lo, bias - 1.96 * sd - pad), max(hi, bias + 1.96 * sd + pad))
        ax.set_title(label)
        ax.set_xlabel('Mean of the two tools')
        ax.tick_params(length=2)
    axes[0].set_ylabel('Affective Lab − BioSPPy')
    fig.tight_layout(pad=0.3, w_pad=0.8)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f'Wrote {OUT}')


if __name__ == '__main__':
    main()
