#!/usr/bin/env python3
"""Build the usability-study data files from WESAD Empatica E4 folders.

WESAD may not be redistributed, so this script is run locally by whoever
holds a copy. It reads only the E4 CSV exports (EDA.csv, IBI.csv, HR.csv),
never the chest .pkl files.

For every subject it finds the 20-minute window with the best IBI coverage,
then picks the two subjects with the highest coverage as datasets A and B.

Outputs (in --out, default study/files/, which is gitignored):
  EDA_A.csv, EDA_B.csv     time (s), eda (uS) at 4 Hz
  IBI_A.csv, IBI_B.csv     time (s), ibi_ms, same 20 minutes
  EDA_lowrate.csv          EDA A resampled to 0.5 Hz (Task 4)
  HR_only.csv              time (s), hr (bpm) at 1 Hz for window A (Task 5)
  EDA_HR_A.csv             time, eda, hr at 4 Hz for window A (paper Fig. 1)
  windows.json             which subject and window each letter is

Usage:
  python3 study/prepare_study_files.py "<folder containing S*_E4_Data>" [--out DIR]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

WINDOW_S = 20 * 60
STEP_S = 30


def read_signal(path):
    raw = pd.read_csv(path, header=None)
    start, fs = float(raw.iloc[0, 0]), float(raw.iloc[1, 0])
    x = raw.iloc[2:, 0].to_numpy(dtype=float)
    return start, fs, x


def read_ibi(path):
    with open(path) as f:
        start = float(f.readline().split(',')[0])
    df = pd.read_csv(path, skiprows=1, header=None, names=['t', 'ibi'])
    return start, df['t'].to_numpy(float), df['ibi'].to_numpy(float) * 1000.0


def best_window(folder):
    eda_start, fs, eda = read_signal(folder / 'EDA.csv')
    ibi_start, ibi_t, ibi_ms = read_ibi(folder / 'IBI.csv')
    # IBI offsets are relative to ibi_start; express them on the EDA clock.
    ibi_t = ibi_t + (ibi_start - eda_start)
    duration = len(eda) / fs
    best = None
    for w0 in np.arange(0, duration - WINDOW_S, STEP_S):
        m = (ibi_t >= w0) & (ibi_t < w0 + WINDOW_S)
        cover = ibi_ms[m].sum() / 1000.0 / WINDOW_S
        if best is None or cover > best[1]:
            best = (float(w0), float(cover), int(m.sum()))
    return best


def extract(folder, w0, out, letter):
    eda_start, fs, eda = read_signal(folder / 'EDA.csv')
    i0, i1 = int(round(w0 * fs)), int(round((w0 + WINDOW_S) * fs))
    seg = eda[i0:i1]
    t = np.arange(len(seg)) / fs
    pd.DataFrame({'time': np.round(t, 3), 'eda': seg}).to_csv(
        out / f'EDA_{letter}.csv', index=False)

    ibi_start, ibi_t, ibi_ms = read_ibi(folder / 'IBI.csv')
    ibi_t = ibi_t + (ibi_start - eda_start)
    m = (ibi_t >= w0) & (ibi_t < w0 + WINDOW_S)
    pd.DataFrame({'time': np.round(ibi_t[m] - w0, 3),
                  'ibi_ms': np.round(ibi_ms[m], 1)}).to_csv(
        out / f'IBI_{letter}.csv', index=False)

    if letter == 'A':
        # Task 4: same EDA, decimated to 0.5 Hz (every 8th sample of 4 Hz).
        step = int(round(fs / 0.5))
        pd.DataFrame({'time': np.round(t[::step], 3), 'eda': seg[::step]}).to_csv(
            out / 'EDA_lowrate.csv', index=False)
        # Task 5: E4 HR.csv only (no IBI), same window.
        hr_start, hr_fs, hr = read_signal(folder / 'HR.csv')
        off = eda_start - hr_start
        j0 = int(round((w0 + off) * hr_fs))
        j1 = int(round((w0 + off + WINDOW_S) * hr_fs))
        hseg = hr[max(j0, 0):j1]
        pd.DataFrame({'time': np.arange(len(hseg)) / hr_fs, 'hr': hseg}).to_csv(
            out / 'HR_only.csv', index=False)
        # Paper Fig. 1: EDA with heart rate interpolated onto the EDA clock.
        hr_t = (np.arange(len(hr)) / hr_fs) - off
        pd.DataFrame({'time': np.round(t, 3), 'eda': seg,
                      'hr': np.round(np.interp(w0 + t, hr_t, hr), 2)}).to_csv(
            out / 'EDA_HR_A.csv', index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--out', default=str(Path(__file__).parent / 'files'))
    args = ap.parse_args()
    root, out = Path(args.root), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    scores = {}
    for folder in sorted(root.rglob('*_E4_Data')):
        if (folder / 'IBI.csv').exists():
            scores[folder.name.split('_')[0]] = (folder, *best_window(folder))
    for sid, (_, w0, cover, n) in sorted(scores.items(), key=lambda kv: -kv[1][2]):
        print(f'{sid:>4}  start {w0/60:6.1f} min  IBI coverage {cover:5.1%}  ({n} beats)')

    ranked = sorted(scores.items(), key=lambda kv: -kv[1][2])[:2]
    meta = {}
    for letter, (sid, (folder, w0, cover, n)) in zip('AB', ranked):
        extract(folder, w0, out, letter)
        meta[letter] = {'subject': sid, 'start_s': w0, 'length_s': WINDOW_S,
                        'ibi_coverage': round(cover, 4), 'beats': n}
    (out / 'windows.json').write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == '__main__':
    main()
