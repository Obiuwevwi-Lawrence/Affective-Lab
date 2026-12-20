"""
benchmark.py — agreement between Affective Lab and established tools
=====================================================================

Runs the same analysis code the web app uses (python/analyze.py) and compares
its outputs with independent reference implementations, window by window:

  1. EDA        Affective Lab vs NeuroKit2's default EDA pipeline and vs
                BioSPPy, plus NeuroKit2 vs BioSPPy as a reference-to-reference
                baseline. Metrics: mean SCL, SCR count, mean SCR amplitude,
                mean SCR rise time.
  2. EDA rate   Affective Lab at 2 Hz and 1 Hz vs Affective Lab at the
                original rate, on decimated copies of the same recordings.
  3. HRV        Affective Lab (NeuroKit2 hrv()) vs hrv-analysis on the same
                cleaned beat intervals. Metrics: SDNN, RMSSD, pNN50, LF, HF,
                LF/HF, SD1, SD2, sample entropy.
  4. HR vs IBI  HRV estimated from averaged heart rate (the app's fallback
                when no beat intervals exist) vs HRV from measured intervals,
                to quantify how rough that approximation is.

For each comparison and metric it reports the number of windows, Spearman's
rho, Lin's concordance correlation coefficient (CCC), mean absolute error
(MAE, also as % of the reference mean) and Bland-Altman bias with 95 %
limits of agreement.

Input data
----------
Empatica E4 exports (the format used by WESAD): any folder holding EDA.csv,
with HR.csv and IBI.csv used when present. Folders are found recursively,
so pointing --data at the WESAD root picks up every S*/S*_E4_Data folder.

  python benchmark/benchmark.py --data /path/to/WESAD --plots

--synthetic N generates N simulated subjects instead. Synthetic results only
show that the script works; do not report them as validation.

Output (benchmark/results/<timestamp>/ unless --out is given)
------
  agreement.csv           one row per comparison and metric
  summary.md              tables, dataset description, settings, versions
  agreement_tables.tex    booktabs tables for a LaTeX paper
  windows_*.csv           per-window values behind every statistic
  bland_altman_*.png      Bland-Altman plots (with --plots)
"""

import argparse
import os
import platform
import subprocess
import sys
import warnings
from datetime import datetime
from pathlib import Path

warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
from scipy import signal as sp
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'python'))
import analyze as al          # the web app's analysis code
import neurokit2 as nk

try:
    from biosppy.signals import eda as biosppy_eda
    import biosppy
except Exception:             # optional reference
    biosppy_eda = None
try:
    import hrvanalysis
except Exception:             # optional reference
    hrvanalysis = None

SCR_MIN_AMPLITUDE = al.SCR_MIN_AMPLITUDE   # same SCR threshold for every tool
BIOSPPY_FS = 16.0             # BioSPPy's fixed 5 Hz low-pass needs fs > 10 Hz

EDA_METRICS = ['scl_mean', 'scr_count', 'scr_amp_mean', 'scr_rise_mean']
HRV_METRICS = ['sdnn', 'rmssd', 'pnn50', 'lf', 'hf', 'lf_hf', 'sd1', 'sd2', 'sampen']
HR_VS_IBI_METRICS = ['sdnn', 'rmssd', 'pnn50', 'lf_hf']
GAP_METRICS = ['rmssd', 'pnn50', 'sd1']   # the difference-based metrics
# (window table, test tool, reference tool, metrics, label)
COMPARISONS = [
    ('eda', 'affective_lab', 'neurokit2', EDA_METRICS, 'EDA: Affective Lab vs NeuroKit2 default'),
    ('eda', 'affective_lab', 'biosppy', EDA_METRICS, 'EDA: Affective Lab vs BioSPPy'),
    ('eda', 'neurokit2', 'biosppy', EDA_METRICS, 'EDA baseline: NeuroKit2 vs BioSPPy'),
    ('eda_sampling_rate', '2hz', 'original', EDA_METRICS,
     'EDA sampling rate: Affective Lab at 2 Hz vs original rate'),
    ('eda_sampling_rate', '1hz', 'original', EDA_METRICS,
     'EDA sampling rate: Affective Lab at 1 Hz vs original rate'),
    ('hrv', 'affective_lab', 'hrvanalysis', HRV_METRICS,
     'HRV: Affective Lab vs hrv-analysis (same beat intervals)'),
    ('hrv', 'gap_aware', 'affective_lab', GAP_METRICS,
     'HRV gaps: Affective Lab adjacent beats only vs joined across gaps'),
    ('hr_vs_ibi', 'hr_derived', 'ibi', HR_VS_IBI_METRICS,
     'HRV approximation: from averaged heart rate vs from measured beat intervals'),
]
METRIC_LABELS = {
    'scl_mean': 'Mean SCL (µS)', 'scr_count': 'SCR count', 'scr_amp_mean': 'Mean SCR amplitude (µS)',
    'scr_rise_mean': 'Mean SCR rise time (s)', 'sdnn': 'SDNN (ms)', 'rmssd': 'RMSSD (ms)',
    'pnn50': 'pNN50 (%)', 'lf': 'LF power (ms²)', 'hf': 'HF power (ms²)', 'lf_hf': 'LF/HF',
    'sd1': 'SD1 (ms)', 'sd2': 'SD2 (ms)', 'sampen': 'Sample entropy',
}


# ══════════════════════════════════════════════════════════════════════════════
# Loading Empatica E4 files
# ══════════════════════════════════════════════════════════════════════════════

def read_e4_signal(path):
    """EDA.csv / HR.csv: row 1 = start time (Unix s), row 2 = rate (Hz), then values."""
    raw = pd.read_csv(path, header=None)
    start, fs = float(raw.iloc[0, 0]), float(raw.iloc[1, 0])
    return start, fs, raw.iloc[2:, 0].astype(float).values


def read_e4_ibi(path):
    """IBI.csv: row 1 = start time, then (offset s, interval s). Gaps are allowed."""
    raw = pd.read_csv(path, header=None)
    start = float(raw.iloc[0, 0])
    offsets = raw.iloc[1:, 0].astype(float).values
    ibi_s = raw.iloc[1:, 1].astype(float).values
    return start + offsets, ibi_s * 1000.0     # beat times (Unix s), intervals (ms)


def find_subjects(roots):
    subjects = []
    for root in roots:
        root = Path(root)
        for eda_path in sorted(root.rglob('EDA.csv')):
            folder = eda_path.parent
            name = str(folder.relative_to(root)) if folder != root else root.name
            subjects.append({
                'name': name,
                'eda': eda_path,
                'hr':  folder / 'HR.csv' if (folder / 'HR.csv').exists() else None,
                'ibi': folder / 'IBI.csv' if (folder / 'IBI.csv').exists() else None,
            })
    return subjects


# ══════════════════════════════════════════════════════════════════════════════
# Synthetic E4 data (to test the script only)
# ══════════════════════════════════════════════════════════════════════════════

def write_synthetic_subjects(out_dir, n, duration_s=1800, seed=0):
    rng = np.random.default_rng(seed)
    out_dir = Path(out_dir)
    for k in range(n):
        folder = out_dir / f'SYN{k + 1:02d}'
        folder.mkdir(parents=True, exist_ok=True)
        start = 1.5e9 + k * 1e5

        # EDA at 4 Hz with spontaneous SCRs, drift and noise
        eda = nk.eda_simulate(duration=duration_s, sampling_rate=4,
                              scr_number=int(rng.integers(10, 40)),
                              drift=float(rng.uniform(-0.05, 0.05)),
                              noise=float(rng.uniform(0.005, 0.02)),
                              random_state=int(rng.integers(1e6)))
        eda = eda - eda.min() + rng.uniform(0.3, 3.0)
        pd.Series(np.r_[start, 4.0, eda]).to_csv(folder / 'EDA.csv', header=False, index=False)

        # RR series with LF (0.1 Hz) and HF (0.25 Hz) oscillations
        base = rng.uniform(700, 950)
        rr, t = [], 0.0
        while t < duration_s:
            v = (base + rng.uniform(10, 40) * np.sin(2 * np.pi * 0.1 * t)
                 + rng.uniform(5, 30) * np.sin(2 * np.pi * 0.25 * t) + rng.normal(0, 15))
            rr.append(v)
            t += v / 1000.0
        rr = np.array(rr)
        beat_t = np.cumsum(rr) / 1000.0
        # E4-style IBI file: drop ~5 % of beats to create gaps, add a few ectopics
        keep = rng.random(len(rr)) > 0.05
        ibi = rr.copy()
        ectopic = rng.choice(len(ibi), size=max(1, len(ibi) // 300), replace=False)
        ibi[ectopic] *= rng.choice([0.6, 1.5], size=len(ectopic))
        ibi_df = pd.DataFrame({'t': beat_t[keep], 'ibi': ibi[keep] / 1000.0})
        with open(folder / 'IBI.csv', 'w') as f:
            f.write(f'{start},IBI\n')
            ibi_df.to_csv(f, header=False, index=False)

        # 1 Hz HR file: instantaneous HR smoothed over 10 s, starting 10 s in
        hr_t = np.arange(10, duration_s)
        inst = np.interp(hr_t, beat_t, 60000.0 / rr)
        hr = pd.Series(inst).rolling(10, min_periods=1).mean().values
        pd.Series(np.r_[start + 10, 1.0, hr]).to_csv(folder / 'HR.csv', header=False, index=False)
    return out_dir


# ══════════════════════════════════════════════════════════════════════════════
# Each tool's EDA output on one recording:
#   tonic (array on the tool's own time base), tonic_fs, peaks_t (s), amps, rise
# ══════════════════════════════════════════════════════════════════════════════

def eda_affective_lab(x, fs):
    c = al.eda_components(x, fs)
    return {'tonic': np.asarray(c['scl']), 'tonic_fs': fs,
            'peaks_t': c['peak_idx'] / fs, 'amps': c['peak_amps'], 'rise': c['rise'],
            'phasic': c['validity'] != 'tonic_only', 'method': c['method']}


def eda_neurokit_default(x, fs):
    signals, info = nk.eda_process(x, sampling_rate=int(round(fs)))
    peaks = np.asarray(info.get('SCR_Peaks', []), dtype=float)
    amps = np.asarray(info.get('SCR_Amplitude', np.full(len(peaks), np.nan)), dtype=float)
    rise = np.asarray(info.get('SCR_RiseTime', np.full(len(peaks), np.nan)), dtype=float)
    keep = ~np.isnan(peaks) & (np.nan_to_num(amps) >= SCR_MIN_AMPLITUDE)
    return {'tonic': signals['EDA_Tonic'].values, 'tonic_fs': fs,
            'peaks_t': peaks[keep] / fs, 'amps': amps[keep], 'rise': rise[keep], 'phasic': True}


def eda_biosppy(x, fs):
    n_up = int(len(x) * BIOSPPY_FS / fs)
    up = np.interp(np.arange(n_up) * fs / BIOSPPY_FS, np.arange(len(x)), x)
    out = biosppy_eda.eda(signal=up, sampling_rate=BIOSPPY_FS, show=False,
                          min_amplitude=SCR_MIN_AMPLITUDE)
    peaks = np.asarray(out['peaks'], dtype=float)
    amps = np.asarray(out['amplitudes'], dtype=float)
    rise = np.asarray(out['rise_times'], dtype=float) if out['rise_times'] is not None else np.full(len(peaks), np.nan)
    keep = amps >= SCR_MIN_AMPLITUDE
    return {'tonic': np.asarray(out['edl']), 'tonic_fs': BIOSPPY_FS,
            'peaks_t': peaks[keep] / BIOSPPY_FS, 'amps': amps[keep], 'rise': rise[keep], 'phasic': True}


def eda_window_metrics(res, t0, t1):
    i0, i1 = int(t0 * res['tonic_fs']), int(t1 * res['tonic_fs'])
    tonic = res['tonic'][i0:i1]
    out = {'scl_mean': float(np.mean(tonic)) if len(tonic) else np.nan}
    if not res['phasic']:
        out.update({'scr_count': np.nan, 'scr_amp_mean': np.nan, 'scr_rise_mean': np.nan})
        return out
    sel = (res['peaks_t'] >= t0) & (res['peaks_t'] < t1)
    amps, rise = res['amps'][sel], res['rise'][sel]
    rise = rise[~np.isnan(rise)]
    out.update({'scr_count': float(sel.sum()),
                'scr_amp_mean': float(np.mean(amps)) if len(amps) else np.nan,
                'scr_rise_mean': float(np.mean(rise)) if len(rise) else np.nan})
    return out


def windows(duration_s, width_s):
    return [(t, t + width_s) for t in np.arange(0, duration_s - width_s + 1e-9, width_s)]


# ══════════════════════════════════════════════════════════════════════════════
# HRV
# ══════════════════════════════════════════════════════════════════════════════

def hrv_affective_lab(nn):
    m = al.hrv_from_ibi(nn)
    return {'sdnn': m['sdnn'], 'rmssd': m['rmssd'], 'pnn50': m['pnn50'],
            'lf': m['lf_power'], 'hf': m['hf_power'], 'lf_hf': m['lf_hf_ratio'],
            'sd1': m['poincare_sd1'], 'sd2': m['poincare_sd2'], 'sampen': m['sample_entropy']}


def hrv_hrvanalysis(nn):
    nn = list(map(float, nn))
    td = hrvanalysis.get_time_domain_features(nn)
    fd = hrvanalysis.get_frequency_domain_features(nn, method='welch', sampling_frequency=4,
                                                   interpolation_method='linear')
    pc = hrvanalysis.get_poincare_plot_features(nn)
    try:
        se = hrvanalysis.get_sampen(nn)['sampen']
    except Exception:
        se = np.nan
    return {'sdnn': td['sdnn'], 'rmssd': td['rmssd'], 'pnn50': td['pnni_50'],
            'lf': fd['lf'], 'hf': fd['hf'], 'lf_hf': fd['lf_hf_ratio'],
            'sd1': pc['sd1'], 'sd2': pc['sd2'], 'sampen': se}


def hrv_from_hr(hr_values, fs):
    """The app's fallback: HRV estimated from a heart-rate (BPM) series."""
    df = pd.DataFrame({'hr': hr_values})
    m, _ = al.analyze_hr(df, 'hr', fs)
    return {'sdnn': m.get('sdnn'), 'rmssd': m.get('rmssd'),
            'pnn50': m.get('pnn50'), 'lf_hf': m.get('lf_hf_ratio')}


# ══════════════════════════════════════════════════════════════════════════════
# Agreement statistics
# ══════════════════════════════════════════════════════════════════════════════

def agreement(test, ref):
    a = np.asarray(test, dtype=float)
    b = np.asarray(ref, dtype=float)
    ok = np.isfinite(a) & np.isfinite(b)   # inf (e.g. undefined SampEn) counts as missing
    a, b = a[ok], b[ok]
    n = len(a)
    row = {'n': n, 'rho': np.nan, 'rho_p': np.nan, 'ccc': np.nan, 'mae': np.nan,
           'mae_pct': np.nan, 'bias': np.nan, 'loa_low': np.nan, 'loa_high': np.nan,
           'ref_mean': float(np.mean(b)) if n else np.nan}
    if n < 3:
        return row
    if np.ptp(a) > 0 and np.ptp(b) > 0:
        rho, p = spearmanr(a, b)
        row.update({'rho': rho, 'rho_p': p})
    # Lin's concordance correlation coefficient
    va, vb = np.var(a), np.var(b)
    cov = np.mean((a - a.mean()) * (b - b.mean()))
    denom = va + vb + (a.mean() - b.mean()) ** 2
    row['ccc'] = 2 * cov / denom if denom > 0 else np.nan
    diff = a - b
    row['mae'] = float(np.mean(np.abs(diff)))
    if abs(np.mean(b)) > 1e-12:
        row['mae_pct'] = row['mae'] / abs(np.mean(b)) * 100
    sd = np.std(diff, ddof=1)
    row.update({'bias': float(np.mean(diff)),
                'loa_low': float(np.mean(diff) - 1.96 * sd),
                'loa_high': float(np.mean(diff) + 1.96 * sd)})
    return row


# ══════════════════════════════════════════════════════════════════════════════
# Benchmarks
# ══════════════════════════════════════════════════════════════════════════════

def run_eda(subjects, width_s, log):
    tools = {'affective_lab': eda_affective_lab, 'neurokit2': eda_neurokit_default}
    if biosppy_eda is not None:
        tools['biosppy'] = eda_biosppy
    rows, rate_rows = [], []
    for s in subjects:
        _, fs, x = read_e4_signal(s['eda'])
        duration = len(x) / fs
        results = {}
        for name, fn in tools.items():
            try:
                results[name] = fn(x, fs)
            except Exception as e:
                log(f'  [{s["name"]}] {name} EDA failed: {e}')
        for t0, t1 in windows(duration, width_s):
            row = {'subject': s['name'], 't_start': t0}
            for name, res in results.items():
                for k, v in eda_window_metrics(res, t0, t1).items():
                    row[f'{name}__{k}'] = v
            rows.append(row)

        # Same recording decimated to lower rates, through the app's pipeline
        if 'affective_lab' in results:
            lower = {}
            for target in (2.0, 1.0):
                q = int(round(fs / target))
                if q < 2 or abs(fs / q - target) > 1e-6:
                    continue
                xd = sp.decimate(x, q, zero_phase=True)
                lower[target] = eda_affective_lab(xd, fs / q)
            for t0, t1 in windows(duration, width_s):
                row = {'subject': s['name'], 't_start': t0}
                for k, v in eda_window_metrics(results['affective_lab'], t0, t1).items():
                    row[f'original__{k}'] = v
                for target, res in lower.items():
                    for k, v in eda_window_metrics(res, t0, t1).items():
                        row[f'{target:g}hz__{k}'] = v
                rate_rows.append(row)
        log(f'  [{s["name"]}] EDA: {duration / 60:.1f} min at {fs:g} Hz, '
            f'{len(windows(duration, width_s))} windows')
    return pd.DataFrame(rows), pd.DataFrame(rate_rows)


def run_hrv(subjects, width_s, min_coverage, log):
    rows, hr_rows = [], []
    for s in subjects:
        if s['ibi'] is None:
            continue
        beat_t, ibi_ms = read_e4_ibi(s['ibi'])
        if len(beat_t) < 30:
            continue
        hr = read_e4_signal(s['hr']) if s['hr'] is not None else None
        t_origin = beat_t[0]
        used = 0
        for t0, t1 in windows(beat_t[-1] - t_origin, width_s):
            sel = (beat_t >= t_origin + t0) & (beat_t < t_origin + t1)
            nn, _, nt = al.clean_ibi(ibi_ms[sel], beat_t[sel])
            coverage = nn.sum() / 1000.0 / width_s
            if coverage < min_coverage or len(nn) < 30:
                continue
            used += 1
            base = {'subject': s['name'], 't_start': t0, 'n_beats': len(nn), 'coverage': coverage}
            al_m = hrv_affective_lab(nn)
            row = dict(base)
            row.update({f'affective_lab__{k}': v for k, v in al_m.items()})
            # What the app reports: differences only between adjacent beats
            succ = al.successive_mask(nn, nt)
            ga = al.hrv_from_ibi(nn, succ)
            row.update({'non_successive_pairs': ga.get('non_successive_pairs', 0),
                        'gap_aware__rmssd': ga['rmssd'], 'gap_aware__pnn50': ga['pnn50'],
                        'gap_aware__sd1': ga['poincare_sd1']})
            if hrvanalysis is not None:
                row.update({f'hrvanalysis__{k}': v for k, v in hrv_hrvanalysis(nn).items()})
            rows.append(row)

            if hr is not None:
                hr_start, hr_fs, hr_vals = hr
                i0 = int(round((t_origin + t0 - hr_start) * hr_fs))
                i1 = int(round((t_origin + t1 - hr_start) * hr_fs))
                if i0 >= 0 and i1 <= len(hr_vals):
                    hr_row = dict(base)
                    hr_row.update({f'ibi__{k}': al_m[k] for k in HR_VS_IBI_METRICS})
                    hr_row.update({f'hr_derived__{k}': v
                                   for k, v in hrv_from_hr(hr_vals[i0:i1], hr_fs).items()})
                    hr_rows.append(hr_row)
        log(f'  [{s["name"]}] HRV: {used} windows with ≥{min_coverage:.0%} beat coverage')
    return pd.DataFrame(rows), pd.DataFrame(hr_rows)


def compare(df, test, ref, metrics, comparison):
    out = []
    for m in metrics:
        a, b = f'{test}__{m}', f'{ref}__{m}'
        if df.empty or a not in df or b not in df:
            continue
        row = {'comparison': comparison, 'test': test, 'reference': ref, 'metric': m}
        row.update(agreement(df[a], df[b]))
        out.append(row)
    return out


# ══════════════════════════════════════════════════════════════════════════════
# Reporting
# ══════════════════════════════════════════════════════════════════════════════

def fmt(v, digits=3):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return '–'
    if isinstance(v, (int, np.integer)):
        return str(v)
    if abs(v) >= 1000:
        return f'{v:.0f}'
    return f'{v:.{digits}f}'


def versions():
    # Read installed package metadata: some libraries' __version__ lags the release
    from importlib.metadata import version, PackageNotFoundError

    def pkg(name, fallback):
        try:
            return version(name)
        except PackageNotFoundError:
            return fallback

    v = {'python': platform.python_version(), 'numpy': pkg('numpy', np.__version__),
         'pandas': pkg('pandas', pd.__version__), 'neurokit2': pkg('neurokit2', nk.__version__)}
    if biosppy_eda is not None:
        v['biosppy'] = pkg('biosppy', biosppy.__version__)
    if hrvanalysis is not None:
        v['hrv-analysis'] = pkg('hrv-analysis', 'installed')
    try:
        v['affective_lab_commit'] = subprocess.check_output(
            ['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'], text=True).strip()
    except Exception:
        pass
    return v


def write_markdown(path, agree, info):
    lines = ['# Affective Lab benchmark results', '']
    if info['synthetic']:
        lines += ['> **Synthetic data.** These numbers only show that the benchmark runs. '
                  'Do not report them as validation.', '']
    lines += [f"Generated {info['when']}.", '',
              '## Data', '',
              f"- Subjects: {info['n_subjects']} ({', '.join(info['subject_names'][:20])}"
              f"{', …' if info['n_subjects'] > 20 else ''})",
              f"- EDA windows: {info['n_eda_windows']} of {info['eda_window']} s",
              f"- HRV windows: {info['n_hrv_windows']} of {info['hrv_window']} s "
              f"(beat coverage ≥ {info['min_coverage']:.0%})",
              f"- HR-vs-IBI windows: {info['n_hr_windows']}", '']
    if info['hrv_window'] < 120:
        lines += [f"> **Short HRV windows ({info['hrv_window']:g} s).** LF power (0.04–0.15 Hz) "
                  "and LF/HF need at least about 2 minutes of data, so treat those rows as "
                  "unreliable. Time-domain and Poincaré metrics are usable on ultra-short windows.", '']
    lines += [
              '## Settings', '',
              f"- SCR minimum amplitude for every tool: {SCR_MIN_AMPLITUDE} µS",
              f"- BioSPPy input resampled to {BIOSPPY_FS:g} Hz (its fixed 5 Hz low-pass needs a higher rate)",
              '- HRV tools receive identical beat intervals, cleaned once with the app\'s '
              'filter (300–2000 ms, ±20 % of the local median); this comparison joins '
              'intervals across gaps, as the reference tools do',
              '- The app itself computes RMSSD, pNN50 and SD1 from adjacent beats only; the '
              '"HRV gaps" table shows how much that changes them',
              '- Statistics: Spearman ρ, Lin\'s CCC, MAE (and as % of the reference mean), '
              'Bland–Altman bias with 95 % limits of agreement (test − reference)', '',
              '## Software versions', '']
    lines += [f'- {k}: {v}' for k, v in info['versions'].items()]
    for comp, g in agree.groupby('comparison', sort=False):
        lines += ['', f'## {comp}', '',
                  '| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |',
                  '|---|---|---|---|---|---|---|']
        for _, r in g.iterrows():
            lines.append(f"| {METRIC_LABELS.get(r.metric, r.metric)} | {r.n} | {fmt(r.rho)} | "
                         f"{fmt(r.ccc)} | {fmt(r.mae)} | {fmt(r.mae_pct, 1)} | "
                         f"{fmt(r.bias)} [{fmt(r.loa_low)}, {fmt(r.loa_high)}] |")
    Path(path).write_text('\n'.join(lines) + '\n')


def write_latex(path, agree, synthetic):
    def tex(s):
        return (s.replace('µ', r'$\mu$').replace('²', r'$^2$').replace('%', r'\%')
                 .replace('ρ', r'$\rho$').replace('–', '--').replace('_', r'\_'))
    parts = [r'% Generated by benchmark/benchmark.py — needs \usepackage{booktabs}']
    if synthetic:
        parts.append(r'% SYNTHETIC DATA: do not use these numbers in a paper.')
    for comp, g in agree.groupby('comparison', sort=False):
        parts += [r'\begin{table}[t]', r'\centering', r'\footnotesize',
                  rf'\caption{{Agreement: {tex(comp)}.}}',
                  r'\begin{tabular}{lrrrrr}', r'\toprule',
                  r'Metric & $n$ & $\rho$ & CCC & MAE & Bias [95\% LoA] \\', r'\midrule']
        for _, r in g.iterrows():
            parts.append(rf"{tex(METRIC_LABELS.get(r.metric, r.metric))} & {r.n} & {fmt(r.rho, 2)} & "
                         rf"{fmt(r.ccc, 2)} & {fmt(r.mae)} & {fmt(r.bias)} [{fmt(r.loa_low)}, {fmt(r.loa_high)}] \\")
        parts += [r'\bottomrule', r'\end{tabular}', r'\end{table}', '']
    Path(path).write_text('\n'.join(parts))


def write_plots(out_dir, frames, agree):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for comp, g in agree.groupby('comparison', sort=False):
        g = g[g.n >= 3]
        if g.empty:
            continue
        df = frames[comp]
        cols = min(3, len(g))
        rows = int(np.ceil(len(g) / cols))
        fig, axes = plt.subplots(rows, cols, figsize=(4 * cols, 3.2 * rows), squeeze=False)
        for ax, (_, r) in zip(axes.flat, g.iterrows()):
            a = df[f'{r.test}__{r.metric}'].astype(float).values
            b = df[f'{r.reference}__{r.metric}'].astype(float).values
            ok = np.isfinite(a) & np.isfinite(b)   # inf (e.g. undefined SampEn) counts as missing
            mean, diff = (a[ok] + b[ok]) / 2, a[ok] - b[ok]
            ax.scatter(mean, diff, s=8, alpha=0.6, color='#3F51B5')
            for y, style in ((r.bias, '-'), (r.loa_low, '--'), (r.loa_high, '--')):
                ax.axhline(y, color='#c62828', linestyle=style, linewidth=1)
            ax.set_title(METRIC_LABELS.get(r.metric, r.metric), fontsize=9)
            ax.set_xlabel('Mean of methods', fontsize=8)
            ax.set_ylabel('Test − reference', fontsize=8)
            ax.tick_params(labelsize=7)
        for ax in list(axes.flat)[len(g):]:
            ax.axis('off')
        fig.suptitle(comp, fontsize=10)
        fig.tight_layout()
        slug = ''.join(ch if ch.isalnum() else '_' for ch in comp.lower()).strip('_')
        fig.savefig(Path(out_dir) / f'bland_altman_{slug}.png', dpi=200)
        plt.close(fig)


# ══════════════════════════════════════════════════════════════════════════════

def main():
    ap = argparse.ArgumentParser(description='Benchmark Affective Lab against reference tools.')
    ap.add_argument('--data', action='append', default=[],
                    help='Folder with Empatica E4 exports (searched recursively). Repeatable.')
    ap.add_argument('--synthetic', type=int, default=0,
                    help='Generate this many simulated subjects (tests the script only).')
    ap.add_argument('--eda-window', type=float, default=60.0, help='EDA window length in s (default 60).')
    ap.add_argument('--hrv-window', type=float, default=300.0, help='HRV window length in s (default 300).')
    ap.add_argument('--min-coverage', type=float, default=0.8,
                    help='Minimum share of an HRV window covered by clean beats (default 0.8).')
    ap.add_argument('--max-subjects', type=int, default=0, help='Use only the first N subjects.')
    ap.add_argument('--out', default=None, help='Output folder.')
    ap.add_argument('--plots', action='store_true', help='Also write Bland–Altman plots (PNG).')
    args = ap.parse_args()

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    out_dir = Path(args.out) if args.out else ROOT / 'benchmark' / 'results' / stamp
    out_dir.mkdir(parents=True, exist_ok=True)
    log_lines = []

    def log(msg):
        print(msg, flush=True)
        log_lines.append(msg)

    roots = list(args.data)
    if args.synthetic:
        roots.append(write_synthetic_subjects(out_dir / 'synthetic_data', args.synthetic))
    if not roots:
        ap.error('give --data FOLDER and/or --synthetic N')
    subjects = find_subjects(roots)
    if args.max_subjects:
        subjects = subjects[:args.max_subjects]
    if not subjects:
        sys.exit('No EDA.csv files found under the given folders.')
    log(f'Found {len(subjects)} subject(s). Output: {out_dir}')
    if biosppy_eda is None:
        log('BioSPPy not installed: EDA comparisons against BioSPPy skipped.')
    if hrvanalysis is None:
        log('hrv-analysis not installed: HRV comparison against hrv-analysis skipped.')

    eda_df, rate_df = run_eda(subjects, args.eda_window, log)
    hrv_df, hr_df = run_hrv(subjects, args.hrv_window, args.min_coverage, log)

    for name, df in (('eda', eda_df), ('eda_sampling_rate', rate_df),
                     ('hrv', hrv_df), ('hr_vs_ibi', hr_df)):
        if not df.empty:
            df.to_csv(out_dir / f'windows_{name}.csv', index=False)

    tables = {'eda': eda_df, 'eda_sampling_rate': rate_df, 'hrv': hrv_df, 'hr_vs_ibi': hr_df}
    rows, frames = [], {}
    for table, test, ref, metrics, comp in COMPARISONS:
        new = compare(tables[table], test, ref, metrics, comp)
        rows += new
        if new:
            frames[comp] = tables[table]

    agree = pd.DataFrame(rows)
    if agree.empty:
        sys.exit('No comparisons could be computed (check the input data).')
    agree.to_csv(out_dir / 'agreement.csv', index=False)

    info = {
        'when': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'synthetic': bool(args.synthetic),
        'n_subjects': len(subjects), 'subject_names': [s['name'] for s in subjects],
        'n_eda_windows': len(eda_df), 'eda_window': args.eda_window,
        'n_hrv_windows': len(hrv_df), 'hrv_window': args.hrv_window,
        'min_coverage': args.min_coverage, 'n_hr_windows': len(hr_df),
        'versions': versions(),
    }
    write_markdown(out_dir / 'summary.md', agree, info)
    write_latex(out_dir / 'agreement_tables.tex', agree, info['synthetic'])
    if args.plots:
        try:
            write_plots(out_dir, frames, agree)
        except Exception as e:
            log(f'Plots skipped: {e}')
    if len(subjects) > 1:
        import per_subject
        res = per_subject.by_subject(out_dir)
        if not res.empty:
            res.to_csv(out_dir / 'agreement_by_subject.csv', index=False)
            per_subject.write_md(out_dir / 'per_subject.md', res)
            log('Per-subject agreement: per_subject.md')
    (out_dir / 'run.log').write_text('\n'.join(log_lines) + '\n')
    log(f'\nDone. See {out_dir / "summary.md"}')


if __name__ == '__main__':
    main()
