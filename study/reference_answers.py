#!/usr/bin/env python3
"""Reference answers for usability Tasks 2 (EDA) and 3 (HRV).

Affective Lab values come from python/analyze.py, called exactly as the
server calls it. NeuroKit2 values are what a newcomer gets by following the
NeuroKit2 documentation with default settings:
  EDA: nk.eda_process(eda, sampling_rate=4); SCL = mean(EDA_Tonic),
       SCR count = sum(SCR_Peaks).
  HRV: peaks = nk.intervals_to_peaks(ibi_ms); nk.hrv_time(peaks, 1000).
       Also shown with intervals_time= given, which keeps the gaps.

Usage: python3 study/reference_answers.py [study/files]
"""
import json
import subprocess
import sys
from pathlib import Path

import neurokit2 as nk
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
FILES = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'study' / 'files'


def affective_lab(csv, colmap, analyses):
    out = subprocess.run([sys.executable, str(ROOT / 'python' / 'analyze.py'), str(csv),
                          'ref', json.dumps(colmap), json.dumps(analyses)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)['metrics']


rows = []
for L in 'AB':
    eda = pd.read_csv(FILES / f'EDA_{L}.csv')
    m = affective_lab(FILES / f'EDA_{L}.csv', {'time': 'time', 'eda': 'eda'}, ['eda'])['eda']
    sig, _ = nk.eda_process(eda['eda'].to_numpy(), sampling_rate=4)
    rows.append((L, 'Mean SCL (uS)', m['scl_mean'], sig['EDA_Tonic'].mean(), None))
    rows.append((L, 'SCR count', m['scr_peaks_count'], int(sig['SCR_Peaks'].sum()), None))

    ibi = pd.read_csv(FILES / f'IBI_{L}.csv')
    h = affective_lab(FILES / f'IBI_{L}.csv', {'time': 'time', 'ibi_ms': 'ibi'}, ['hr'])['hr']
    p1 = nk.intervals_to_peaks(ibi['ibi_ms'].to_numpy())
    t1 = nk.hrv_time(p1, sampling_rate=1000)
    p2 = nk.intervals_to_peaks(ibi['ibi_ms'].to_numpy(), intervals_time=ibi['time'].to_numpy())
    t2 = nk.hrv_time(p2, sampling_rate=1000)
    rows.append((L, 'RMSSD (ms)', h['rmssd'], t1['HRV_RMSSD'][0], t2['HRV_RMSSD'][0]))
    rows.append((L, 'SDNN (ms)', h['sdnn'], t1['HRV_SDNN'][0], t2['HRV_SDNN'][0]))

df = pd.DataFrame(rows, columns=['dataset', 'metric', 'affective_lab',
                                 'neurokit2_default', 'neurokit2_with_times'])
print(df.to_string(index=False, float_format=lambda v: f'{v:.3f}'))
df.to_csv(FILES / 'reference_answers.csv', index=False)
