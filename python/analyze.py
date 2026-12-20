"""
analyze.py — Affective Lab comprehensive signal processing backend.

All decomposition, feature extraction, windowing, and plot-data preparation
happens here. The frontend receives ready-to-render arrays only.

EDA features: SCL, SCR, amplitude, latency, rise/recovery time, NS-SCRs, AUC,
              tonic/phasic decomposition, IPI, time-windowed averages.
HR/HRV features: time-domain (SDNN, RMSSD, pNN50), frequency-domain (LF, HF,
                  LF/HF, PSD), nonlinear (Poincaré SD1/SD2, SampEn, DFA).
Cross-modal: arousal timeline, stress heatmap, correlation scatters,
             valence-arousal circumplex.
"""

import sys
import json
import warnings
warnings.filterwarnings('ignore')

import pandas as pd
import numpy as np
import neurokit2 as nk
from scipy import signal as sp
from scipy.stats import pearsonr
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA

MAX_PTS    = 2000   # max samples sent per trace
N_WINDOWS  = 10     # time windows for windowed feature averages


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def build_col_map(df, claude_map):
    col_map = {}
    for orig, stype in claude_map.items():
        if stype == 'unknown':
            continue
        match = next((c for c in df.columns
                      if c.strip().lower() == orig.strip().lower()), None)
        if match and stype not in col_map:
            col_map[stype] = match
    return col_map


def clean_signal(arr):
    return pd.Series(arr, dtype=float).ffill().bfill().fillna(0).values


def ds(arr, max_pts=MAX_PTS):
    arr = [None if (x is None or (isinstance(x, float) and np.isnan(x)))
           else x for x in arr]
    if len(arr) <= max_pts:
        return arr
    step = len(arr) / max_pts
    return [arr[int(i * step)] for i in range(max_pts)]


def to_list(series):
    vals = pd.to_numeric(series, errors='coerce').values
    return [None if np.isnan(v) else round(float(v), 6) for v in vals]


def safe(v, digits=6):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return None
    return round(float(v), digits)


def histogram(arr, bins=30):
    arr = np.asarray(arr, dtype=float)
    arr = arr[~np.isnan(arr)]
    if len(arr) == 0:
        return [], []
    counts, edges = np.histogram(arr, bins=bins)
    return counts.tolist(), [round(float(e), 6) for e in edges.tolist()]


def infer_fs(df, time_col, default=64):
    """Infer Hz from numeric seconds, numeric ms, or datetime strings."""
    try:
        col = df[time_col]
        t_num = pd.to_numeric(col, errors='coerce').dropna().values
        if len(t_num) > 1:
            dt = np.median(np.diff(t_num))
            if 0 < dt < 1e6:
                fs = 1.0 / dt
                return fs / 1000.0 if fs > 1000 else fs
        t_dt = pd.to_datetime(col, errors='coerce').dropna()
        if len(t_dt) > 1:
            dt_ms = np.median(np.diff(t_dt.values)
                              .astype('timedelta64[ms]').astype(float))
            if dt_ms > 0:
                return 1000.0 / dt_ms
    except Exception:
        pass
    return float(default)


def time_windows(arr, t_s, n=N_WINDOWS):
    """Split signal into n equal time windows. Return (window_centers, window_means)."""
    arr = np.asarray(arr, dtype=float)
    t   = np.asarray(t_s, dtype=float)
    if len(arr) < n:
        return [], []
    splits = np.array_split(arr, n)
    t_splits = np.array_split(t, n)
    centers = [float(np.mean(ts)) for ts in t_splits]
    means   = [safe(np.nanmean(s)) for s in splits]
    return centers, means


# ══════════════════════════════════════════════════════════════════════════════
# PREPROCESSING
# ══════════════════════════════════════════════════════════════════════════════

def butter_filter(data, cutoff, fs, btype, order=4):
    nyq = fs / 2.0
    wn  = ([c / nyq for c in cutoff] if isinstance(cutoff, (list, tuple))
           else cutoff / nyq)
    wn  = np.clip(wn, 1e-4, 0.9999)
    b, a = sp.butter(order, wn, btype=btype)
    return sp.filtfilt(b, a, data)


# Sampling-rate thresholds for EDA. SCRs rise over roughly 1–3 s, so they
# cannot be resolved below ~1 Hz; 4 Hz is the usual minimum for reliable
# SCR timing (e.g. Empatica E4 records EDA at 4 Hz).
EDA_MIN_FS_PHASIC = 1.0
EDA_FULL_FS       = 4.0
SCR_MIN_AMPLITUDE = 0.01   # µS, minimum amplitude for an SCR to count
SCR_MAX_RISE_S    = 5.0    # s, onset search window before each peak
SCR_MAX_RECOVERY_S = 20.0  # s, search window for half recovery after a peak


def preprocess_eda(raw, fs):
    """Remove high-frequency noise only.

    No high-pass filtering or detrending here: the slow tonic level (SCL) is
    part of what the decomposition has to estimate, so removing it first
    would make the SCL output meaningless.
    """
    if len(raw) < 8:
        return raw
    try:
        if fs >= EDA_FULL_FS:
            return butter_filter(raw, min(5.0, fs * 0.4), fs, 'low')
        # Too few samples per second for a stable Butterworth design:
        # a short median filter removes isolated spikes instead.
        return (pd.Series(raw).rolling(3, center=True, min_periods=1)
                .median().values)
    except Exception:
        return raw


def decompose_eda(cleaned, fs):
    """Split EDA into tonic and phasic parts and detect SCRs.

    Uses cvxEDA (Greco et al., 2016) through NeuroKit2. Falls back to
    NeuroKit2's high-pass method only if cvxEDA is unavailable or fails;
    the method actually used is returned so it can be reported.
    """
    sr = int(round(fs))
    last_err = None
    for method in ('cvxeda', 'highpass'):
        try:
            phasic_df = nk.eda_phasic(cleaned, sampling_rate=sr, method=method)
            scl = phasic_df['EDA_Tonic'].values
            scr = phasic_df['EDA_Phasic'].values
            # amplitude_min=0 turns off NeuroKit2's relative cutoff (10 % of the
            # largest peak), which lets one artefact hide most real SCRs. The
            # fixed SCR_MIN_AMPLITUDE in µS is applied by the caller instead.
            _, info = nk.eda_peaks(scr, sampling_rate=sr, method='neurokit',
                                   amplitude_min=0)
            return scl, scr, info, method
        except Exception as e:
            last_err = e
    raise RuntimeError(f'EDA decomposition failed: {last_err}')


def preprocess_hr(raw, fs):
    s = pd.Series(raw).clip(30, 220)
    window = max(3, int(3 * fs)) if fs >= 1.0 else 3
    return s.rolling(window, center=True, min_periods=1).median().values


# ══════════════════════════════════════════════════════════════════════════════
# EDA / GSR — comprehensive
# ══════════════════════════════════════════════════════════════════════════════

def _info_array(info, key, n_peaks):
    arr = np.asarray(info.get(key, []), dtype=float)
    return arr if len(arr) == n_peaks else np.full(n_peaks, np.nan)


def scr_trough_to_peak(scr, peaks, fs):
    """Amplitude, rise time and half-recovery time for each SCR peak.

    The onset is the nearest trough before the peak: walking back from the
    peak while the phasic signal keeps falling (trough-to-peak scoring).
    If the walk reaches SCR_MAX_RISE_S seconds without finding a trough, the
    signal has been rising steadily for longer than an SCR rises, so the
    rise time is unknown (NaN) and the amplitude covers only that window.
    This stops slow ramps from being scored as SCRs that rise for 10 s or
    more.

    Half recovery is the first point after the peak where the signal falls
    to half the amplitude, searched up to the next peak or
    SCR_MAX_RECOVERY_S seconds; NaN if it never does.
    """
    n = len(scr)
    w_rise = max(1, int(round(SCR_MAX_RISE_S * fs)))
    w_rec  = max(1, int(round(SCR_MAX_RECOVERY_S * fs)))
    amps = np.full(len(peaks), np.nan)
    rise = np.full(len(peaks), np.nan)
    rec  = np.full(len(peaks), np.nan)
    for i, pk in enumerate(peaks):
        start = max(0, pk - w_rise)
        if pk <= start:
            continue
        onset = pk
        while onset > start and scr[onset - 1] < scr[onset]:
            onset -= 1
        amps[i] = scr[pk] - scr[onset]
        if onset > start or (onset == 0 and pk - onset < w_rise):
            # found a trough (or the recording start) within the window
            if onset < pk:
                rise[i] = (pk - onset) / fs
        if amps[i] > 0:
            stop = min(n, pk + w_rec + 1)
            if i + 1 < len(peaks):
                stop = min(stop, peaks[i + 1] + 1)
            after = scr[pk + 1:stop]
            below = np.where(after <= scr[pk] - amps[i] / 2)[0]
            if len(below):
                rec[i] = (below[0] + 1) / fs
    return amps, rise, rec


def eda_components(raw, fs):
    """Core EDA steps shared by the app and the benchmark.

    Cleans the signal, decides what the sampling rate supports, decomposes
    it and keeps SCRs above the minimum amplitude. Rise and recovery times
    are aligned with peak_idx and may contain NaN.
    """
    raw    = clean_signal(np.asarray(raw, dtype=float))
    raw_nn = raw - raw.min() if raw.min() < 0 else raw
    cleaned = preprocess_eda(raw_nn, fs)

    if fs < EDA_MIN_FS_PHASIC:
        validity = 'tonic_only'
        note = (f'Sampling rate {fs:.4g} Hz is below {EDA_MIN_FS_PHASIC:g} Hz. '
                'SCRs last a few seconds and cannot be resolved, so phasic '
                'and SCR metrics are not computed. Only the slow tonic '
                'level (SCL) is reported.')
    elif fs < EDA_FULL_FS:
        validity = 'limited'
        note = (f'Sampling rate {fs:.4g} Hz is below {EDA_FULL_FS:g} Hz. '
                'SCR counts are usable but rise and recovery times are '
                'imprecise.')
    else:
        validity, note = 'full', None

    empty = np.array([])
    c = {'raw_nn': raw_nn, 'cleaned': cleaned, 'validity': validity, 'note': note,
         'scl': cleaned, 'scr': None, 'method': 'none (tonic only)',
         'peak_idx': np.array([], dtype=int), 'peak_amps': empty,
         'rise': empty, 'recovery': empty, 'neg_pct': 0.0}
    if validity == 'tonic_only':
        # At this resolution the recorded signal is itself the tonic level
        return c

    scl, scr, info, method = decompose_eda(cleaned, fs)
    all_peaks = np.asarray(info.get('SCR_Peaks', []), dtype=float)
    all_peaks = all_peaks[~np.isnan(all_peaks)].astype(int)
    all_amps, all_rise, all_rec = scr_trough_to_peak(scr, all_peaks, fs)
    keep = np.nan_to_num(all_amps) >= SCR_MIN_AMPLITUDE
    c.update({'scl': scl, 'scr': scr, 'method': method,
              'peak_idx': all_peaks[keep], 'peak_amps': all_amps[keep],
              'rise': all_rise[keep], 'recovery': all_rec[keep],
              'neg_pct': float(np.mean(scl < 0) * 100)})
    return c


def analyze_eda(df, col, fs):
    metrics, plots = {}, {}
    try:
        c          = eda_components(pd.to_numeric(df[col], errors='coerce').values, fs)
        raw_nn, cleaned, scl, scr = c['raw_nn'], c['cleaned'], c['scl'], c['scr']
        interval_s = 1.0 / fs if fs > 0 else 1.0
        n          = len(cleaned)
        t_s        = [round(i * interval_s, 4) for i in range(n)]
        dur_min    = max(n * interval_s / 60.0, 1e-6)

        validity = c['validity']
        metrics['eda_validity'] = validity
        if c['note']:
            metrics['eda_validity_note'] = c['note']
        metrics['eda_decomposition_method'] = c['method']
        has_phasic = validity != 'tonic_only'

        peak_idx, peak_amps = c['peak_idx'], c['peak_amps']
        rise_times     = c['rise'][~np.isnan(c['rise'])]
        recovery_times = c['recovery'][~np.isnan(c['recovery'])]
        if c['neg_pct'] > 0:
            metrics['eda_quality_note'] = (
                f"The tonic estimate is negative for {c['neg_pct']:.1f}% of samples, "
                'which is physically impossible. This usually comes from '
                'motion artefacts (sudden spikes) in the raw signal; inspect '
                'the raw EDA plot before relying on SCL and SCR values.')

        # ── tonic / overall metrics (valid at any rate) ───────────────────────
        metrics.update({
            'scl_mean':     safe(np.mean(scl)),
            'scl_std':      safe(np.std(scl)),
            'scl_min':      safe(np.min(scl)),
            'scl_max':      safe(np.max(scl)),
            'eda_mean':     safe(np.mean(cleaned)),
            'eda_std':      safe(np.std(cleaned)),
            'eda_min':      safe(np.min(cleaned)),
            'eda_max':      safe(np.max(cleaned)),
            'auc_eda':      safe(float(np.trapezoid(cleaned, dx=interval_s)), 4),
            'duration_min': safe(dur_min, 2),
        })

        # ── phasic / SCR metrics (only when resolvable) ───────────────────────
        if has_phasic:
            scr_rate = len(peak_idx) / dur_min
            metrics.update({
                'scr_peaks_count':     int(len(peak_idx)),
                'scr_rate_per_min':    safe(scr_rate, 3),
                'scr_min_amplitude_threshold': SCR_MIN_AMPLITUDE,
                'scr_mean_amplitude':  safe(np.mean(peak_amps)) if len(peak_amps) else 0.0,
                'scr_max_amplitude':   safe(np.max(peak_amps))  if len(peak_amps) else 0.0,
                'scr_std_amplitude':   safe(np.std(peak_amps))  if len(peak_amps) else 0.0,
                # Rise time = SCR onset to peak. Latency (stimulus to onset)
                # needs event markers, which uploaded files do not have.
                'scr_mean_rise_s':     safe(np.mean(rise_times), 3) if len(rise_times) else None,
                'scr_mean_recovery_s': safe(np.mean(recovery_times), 3) if len(recovery_times) else None,
                'auc_scr':             safe(float(np.trapezoid(np.abs(scr), dx=interval_s)), 4),
                'arousal_index':       safe(min(scr_rate / 3.0, 1.0), 4),
                'scr_note': ('No stimulus markers are available, so all SCRs '
                             'are non-specific and latency is not computed.'),
            })
            if len(peak_idx) > 1:
                ipi = np.diff(peak_idx) * interval_s
                metrics['ipi_mean_s'] = safe(np.mean(ipi), 3)
                metrics['ipi_std_s']  = safe(np.std(ipi),  3)

        # ── time-windowed features (N_WINDOWS bins, plot-ready) ───────────────
        wt_scl, wm_scl = time_windows(scl,     t_s)
        wt_eda, wm_eda = time_windows(cleaned, t_s)
        plots['windowed'] = {
            'scl': {'t': wt_scl, 'y': wm_scl, 'label': 'SCL mean (µS)'},
            'eda': {'t': wt_eda, 'y': wm_eda, 'label': 'EDA mean (µS)'},
        }
        if has_phasic:
            wt_scr, wm_scr = time_windows(np.abs(scr), t_s)
            plots['windowed']['scr'] = {'t': wt_scr, 'y': wm_scr,
                                        'label': '|SCR| mean (µS)'}
            wt_rate, wm_rate = [], []
            splits = np.array_split(np.arange(n), N_WINDOWS)
            t_sp   = np.array_split(np.asarray(t_s), N_WINDOWS)
            for i, seg in enumerate(splits):
                if len(seg) == 0:
                    continue
                pks_in  = np.sum((peak_idx >= seg[0]) & (peak_idx <= seg[-1]))
                seg_dur = max((seg[-1] - seg[0] + 1) * interval_s / 60.0, 1e-9)
                wt_rate.append(float(np.mean(t_sp[i])))
                wm_rate.append(safe(pks_in / seg_dur, 3))
            plots['windowed']['rate'] = {'t': wt_rate, 'y': wm_rate,
                                         'label': 'SCR rate (/min)'}

        # ── continuous plot data ───────────────────────────────────────────────
        plots['raw']     = {'t': ds(t_s), 'y': ds(to_list(pd.Series(raw_nn)))}
        plots['cleaned'] = {'t': ds(t_s), 'y': ds(to_list(pd.Series(cleaned)))}
        plots['scl']     = {'t': ds(t_s), 'y': ds(to_list(pd.Series(scl)))}
        h_c, h_e = histogram(scl, bins=30)
        plots['scl_hist'] = {'counts': h_c, 'edges': h_e}

        if has_phasic:
            plots['scr'] = {'t': ds(t_s), 'y': ds(to_list(pd.Series(scr)))}
            plots['scr_peaks'] = {
                't':   [round(p * interval_s, 4) for p in peak_idx],
                'amp': [safe(a) for a in peak_amps.tolist()],
            }
            plots['decomposition'] = {
                't':       ds(t_s),
                'cleaned': ds(to_list(pd.Series(cleaned))),
                'scl':     ds(to_list(pd.Series(scl))),
                'scr':     ds(to_list(pd.Series(scr))),
                'peaks_t': [round(p * interval_s, 4) for p in peak_idx],
                'peaks_y': [safe(scr[p]) for p in peak_idx],
            }
            if len(peak_amps) > 1:
                h_c2, h_e2 = histogram(peak_amps, bins=20)
                plots['scr_amp_hist'] = {'counts': h_c2, 'edges': h_e2}
            if len(peak_idx) > 2:
                h_c3, h_e3 = histogram(np.diff(peak_idx) * interval_s, bins=15)
                plots['ipi_hist'] = {'counts': h_c3, 'edges': h_e3}
            if len(rise_times) > 1:
                h_cr, h_er = histogram(rise_times, bins=15)
                plots['rise_hist'] = {'counts': h_cr, 'edges': h_er}
            auc_cumulative = np.cumsum(np.abs(scr)) * interval_s
            plots['auc_timeline'] = {'t': ds(t_s),
                                     'y': ds(to_list(pd.Series(auc_cumulative)))}
            step2  = max(1, n // MAX_PTS)
            idx_ds = list(range(0, n, step2))
            plots['scl_vs_scr'] = {
                'scl': [safe(scl[i]) for i in idx_ds],
                'scr': [safe(scr[i]) for i in idx_ds],
            }

    except Exception as e:
        metrics['eda_error'] = str(e)
        import traceback
        print(traceback.format_exc(), file=sys.stderr)

    return metrics, plots


# Which EDA plot ids are backed by which entry in the EDA plot data
EDA_PLOT_KEYS = {
    'eda_raw': 'raw', 'eda_cleaned': 'cleaned', 'eda_scl': 'scl',
    'eda_scr': 'scr', 'eda_scr_peaks': 'scr_peaks', 'eda_decomp': 'decomposition',
    'eda_scl_hist': 'scl_hist', 'eda_scr_amp_hist': 'scr_amp_hist',
    'eda_ipi_hist': 'ipi_hist', 'eda_scl_vs_scr': 'scl_vs_scr',
    'eda_auc': 'auc_timeline', 'eda_rise_hist': 'rise_hist',
    'eda_windowed_scl': ('windowed', 'scl'), 'eda_windowed_scr': ('windowed', 'scr'),
    'eda_windowed_rate': ('windowed', 'rate'), 'eda_windowed_eda': ('windowed', 'eda'),
}


def eda_plots_available(plots):
    out = []
    for pid, key in EDA_PLOT_KEYS.items():
        if isinstance(key, tuple):
            if key[1] in plots.get(key[0], {}):
                out.append(pid)
        elif key in plots:
            out.append(pid)
    return out


# ══════════════════════════════════════════════════════════════════════════════
# HR / HRV — time-domain + frequency-domain + nonlinear
# ══════════════════════════════════════════════════════════════════════════════

def analyze_hr(df, col, fs):
    metrics, plots = {}, {}
    try:
        raw        = clean_signal(pd.to_numeric(df[col], errors='coerce').values)
        smoothed   = preprocess_hr(raw, fs)
        interval_s = 1.0 / fs if fs > 0 else 1.0
        n          = len(raw)
        t_s        = [round(i * interval_s, 4) for i in range(n)]
        rr_ms      = 60000.0 / np.clip(smoothed, 30, 220)

        # ── basic stats ───────────────────────────────────────────────────────
        metrics.update({
            'mean_hr':   safe(np.mean(smoothed), 4),
            'min_hr':    safe(np.min(smoothed),  4),
            'max_hr':    safe(np.max(smoothed),  4),
            'hr_range':  safe(np.max(smoothed) - np.min(smoothed), 4),
            'mean_rr_ms':safe(np.mean(rr_ms), 4),
        })

        # ── time-domain HRV (only valid at ≥1 Hz) ────────────────────────────
        if fs >= 1.0 and len(rr_ms) > 10:
            metrics['hrv_source'] = 'hr_derived'
            metrics['hrv_note'] = (
                'RR intervals are estimated as 60000/HR from averaged heart '
                'rate, not measured beat to beat. These HRV values are '
                'approximations and are not comparable to ECG or PPG '
                'beat-based HRV. Map an IBI/RR column for standard HRV.')
            diff_rr = np.diff(rr_ms)
            rmssd   = float(np.sqrt(np.mean(diff_rr ** 2)))
            sdnn    = float(np.std(rr_ms))
            nn50    = int(np.sum(np.abs(diff_rr) > 50))
            metrics.update({
                'rmssd':        safe(rmssd, 4),
                'sdnn':         safe(sdnn,  4),
                'nn50':         nn50,
                'pnn50':        safe(nn50 / max(len(diff_rr), 1) * 100, 4),
                'stress_index': safe(1.0 - min(rmssd / 100.0, 1.0), 4),
            })

            # ── frequency-domain HRV (Welch PSD on RR series) ────────────────
            try:
                psd_plot = rr_psd(rr_ms)
                if psd_plot is None:
                    raise ValueError('RR series too short for spectral analysis')
                freqs, psd = psd_plot.pop('_freqs'), psd_plot.pop('_psd')

                lf_mask = (freqs >= 0.04) & (freqs < 0.15)
                hf_mask = (freqs >= 0.15) & (freqs < 0.40)
                lf_pow  = float(np.trapezoid(psd[lf_mask], freqs[lf_mask])) if lf_mask.any() else 0
                hf_pow  = float(np.trapezoid(psd[hf_mask], freqs[hf_mask])) if hf_mask.any() else 0

                metrics.update({
                    'lf_power':   safe(lf_pow,  6),
                    'hf_power':   safe(hf_pow,  6),
                    'lf_hf_ratio':safe(lf_pow / max(hf_pow, 1e-12), 4),
                })

                plots['psd'] = psd_plot
            except Exception as e:
                metrics['psd_error'] = str(e)

            # ── nonlinear HRV ─────────────────────────────────────────────────
            try:
                rr_clean2 = rr_ms[~np.isnan(rr_ms)]
                if len(rr_clean2) > 20:
                    # Poincaré SD1 / SD2
                    d    = np.diff(rr_clean2)
                    sd1  = float(np.sqrt(np.var(d) / 2))
                    sd2  = float(np.sqrt(2 * np.var(rr_clean2) - np.var(d) / 2))
                    metrics['poincare_sd1'] = safe(sd1, 4)
                    metrics['poincare_sd2'] = safe(sd2, 4)
                    metrics['poincare_ratio'] = safe(sd1 / max(sd2, 1e-9), 4)

                    # Sample Entropy (m=2, r=0.2*std)
                    try:
                        se, _ = nk.entropy_sample(rr_clean2, dimension=2,
                                                  tolerance=0.2 * np.std(rr_clean2))
                        metrics['sample_entropy'] = safe(se, 6)
                    except Exception:
                        metrics['sample_entropy'] = None

                    # Detrended Fluctuation Analysis (alpha exponent)
                    try:
                        alpha, _ = nk.fractal_dfa(rr_clean2)
                        metrics['dfa_alpha'] = safe(alpha, 4)
                    except Exception:
                        metrics['dfa_alpha'] = None

            except Exception as e:
                metrics['nonlinear_error'] = str(e)

        else:
            # Low-freq proxy
            hr_var = float(np.std(smoothed))
            metrics['hrv_source'] = 'none'
            metrics.update({
                'hr_variability_std':  safe(hr_var, 4),
                'hr_variability_note': (
                    f'fs={round(fs,5)} Hz too low for beat-to-beat HRV. '
                    f'HR std={hr_var:.2f} BPM reported as long-term variability proxy.'
                ),
                'stress_index': safe(
                    (min(max((float(np.mean(smoothed))-60)/60.,0),1.)
                     + 1.-min(hr_var/20.,1.)) / 2., 4),
            })

        # ── time-windowed HRV (compute each metric properly per window) ──────
        rr_arr    = rr_ms  # full RR series
        t_arr     = np.asarray(t_s)
        seg_rr    = np.array_split(rr_arr, N_WINDOWS)
        seg_hr    = np.array_split(smoothed, N_WINDOWS)
        seg_t     = np.array_split(t_arr,   N_WINDOWS)

        wt = [float(np.mean(s)) for s in seg_t]   # window centre times

        def _wm(segs, fn):
            out = []
            for s in segs:
                s = s[~np.isnan(s)]
                try:    out.append(safe(fn(s), 4) if len(s) > 1 else None)
                except: out.append(None)
            return out

        w_mean_hr  = _wm(seg_hr,  np.mean)
        w_mean_rr  = _wm(seg_rr,  np.mean)
        w_sdnn     = _wm(seg_rr,  np.std)
        w_rmssd    = _wm(seg_rr,  lambda s: np.sqrt(np.mean(np.diff(s)**2)) if len(s)>1 else np.nan)
        w_nn50     = _wm(seg_rr,  lambda s: float(np.sum(np.abs(np.diff(s)) > 50)) if len(s)>1 else np.nan)
        w_pnn50    = _wm(seg_rr,  lambda s: float(np.sum(np.abs(np.diff(s))>50)/max(len(s)-1,1)*100) if len(s)>1 else np.nan)

        plots['windowed'] = {
            'hr':    {'t': wt, 'y': w_mean_hr, 'label': 'Mean HR (BPM)'},
            'rr':    {'t': wt, 'y': w_mean_rr, 'label': 'Mean RR (ms)'},
            'sdnn':  {'t': wt, 'y': w_sdnn,    'label': 'SDNN (ms)'},
            'rmssd': {'t': wt, 'y': w_rmssd,   'label': 'RMSSD (ms)'},
            'nn50':  {'t': wt, 'y': w_nn50,    'label': 'NN50 (beats)'},
            'pnn50': {'t': wt, 'y': w_pnn50,   'label': 'pNN50 (%)'},
        }

        # ── continuous plots ──────────────────────────────────────────────────
        plots['raw']      = {'t': ds(t_s), 'y': ds(to_list(pd.Series(raw)))}
        plots['smoothed'] = {'t': ds(t_s), 'y': ds(to_list(pd.Series(smoothed)))}
        plots['rr']       = {'t': ds(t_s), 'y': ds(to_list(pd.Series(rr_ms)))}

        h_c, h_e = histogram(smoothed, bins=40)
        plots['hr_hist'] = {'counts': h_c, 'edges': h_e}

        rr_c  = rr_ms[~np.isnan(rr_ms)]
        step  = max(1, len(rr_c) // MAX_PTS)
        rr_ds = rr_c[::step]
        plots['poincare'] = {
            'rr_n':  [safe(v) for v in rr_ds[:-1].tolist()],
            'rr_n1': [safe(v) for v in rr_ds[1:].tolist()],
        }

    except Exception as e:
        metrics['hr_error'] = str(e)
        import traceback
        print(traceback.format_exc(), file=sys.stderr)
    return metrics, plots


# ══════════════════════════════════════════════════════════════════════════════
# HRV from measured beat-to-beat intervals (IBI / RR / NN)
# ══════════════════════════════════════════════════════════════════════════════

IBI_MIN_MS, IBI_MAX_MS = 300.0, 2000.0   # 30–200 BPM


def clean_ibi(values, times=None):
    """Return artefact-filtered intervals in ms, plus the number removed.

    Accepts seconds or milliseconds (decided from the median). Removes
    intervals outside 300–2000 ms and those differing by more than 20 %
    from the local median of their neighbours, a common ectopic-beat rule.
    If beat times are given, returns (ibi, removed, times) with the times of
    the intervals that were kept.
    """
    ibi = pd.to_numeric(pd.Series(values), errors='coerce').values.astype(float)
    t = None if times is None else np.asarray(times, dtype=float)
    keep = ~np.isnan(ibi)
    if t is not None:
        keep &= ~np.isnan(t)
    ibi = ibi[keep]
    t = None if t is None else t[keep]
    n_in = len(ibi)
    if n_in:
        if np.median(ibi) < 3.0:            # given in seconds
            ibi = ibi * 1000.0
        ok = (ibi >= IBI_MIN_MS) & (ibi <= IBI_MAX_MS)
        ibi = ibi[ok]
        t = None if t is None else t[ok]
        if len(ibi) >= 5:
            local = pd.Series(ibi).rolling(5, center=True, min_periods=1).median().values
            ok = np.abs(ibi - local) <= 0.2 * local
            ibi = ibi[ok]
            t = None if t is None else t[ok]
    if times is None:
        return ibi, n_in - len(ibi)
    return ibi, n_in - len(ibi), t


IBI_GAP_TOL_MS = 50.0   # beat times may be quantised (e.g. 1/64 s)


def beat_times_s(series):
    """Beat times in seconds from a time column, or None if unusable."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return (series - series.dropna().iloc[0]).dt.total_seconds().values
    num = pd.to_numeric(series, errors='coerce')
    if num.notna().mean() > 0.9:
        return num.values.astype(float)
    dt = pd.to_datetime(series, errors='coerce')
    if dt.notna().mean() > 0.9:
        return (dt - dt.dropna().iloc[0]).dt.total_seconds().values
    return None


def successive_mask(ibi, times):
    """Which successive differences join two adjacent beats.

    ibi[i] and ibi[i+1] are adjacent when the time between their beat
    timestamps equals one interval, i.e. no beat is missing between them
    (a gap in the recording, or a beat removed as an artefact). Works with
    times marking either the end of each interval (Empatica) or its start,
    in seconds or milliseconds. Returns None when the times do not describe
    beats (e.g. a fixed-rate clock), in which case all intervals are
    treated as adjacent.
    """
    if times is None or len(ibi) < 3 or len(times) != len(ibi):
        return None
    dt = np.diff(np.asarray(times, dtype=float))
    best = None
    for scale in (1000.0, 1.0):                     # seconds, then ms
        for ref in (ibi[1:], ibi[:-1]):             # end-, then start-stamped
            ok = np.abs(dt * scale - ref) <= IBI_GAP_TOL_MS
            if best is None or ok.mean() > best.mean():
                best = ok
    # Most pairs must line up, otherwise this is not a beat-time column.
    return best if best.mean() >= 0.5 else None


def hrv_from_ibi(ibi, successive=None):
    """Core HRV metrics from cleaned intervals in ms (NeuroKit2 hrv()).

    Shared by the app and the benchmark. `successive` (from
    successive_mask) marks which neighbouring intervals are adjacent beats;
    the difference-based metrics (RMSSD, NN50, pNN50, SD1) then use only
    those pairs, so a gap in the recording is not read as one large beat-to-
    beat change. Without it every pair counts, as in most HRV tools.
    """
    ibi = np.asarray(ibi, dtype=float)
    peaks = np.concatenate([[0], np.cumsum(ibi)]).round().astype(int)
    h = nk.hrv(peaks, sampling_rate=1000).iloc[0]
    # hrv() normalises the spectrum; recompute LF/HF in absolute ms²
    try:
        f = nk.hrv_frequency(peaks, sampling_rate=1000, normalize=False).iloc[0]
        for key in ('HRV_LF', 'HRV_HF', 'HRV_LFHF'):
            if key in f:
                h[key] = f[key]
    except Exception:
        pass

    def g(key, digits=4):
        return safe(h[key], digits) if key in h else None

    mean_nn = float(np.mean(ibi))
    diff = np.diff(ibi)
    out = {
        'mean_rr_ms':       safe(mean_nn, 4),
        'mean_hr_from_ibi': safe(60000.0 / mean_nn, 4),
        'sdnn':             g('HRV_SDNN'),
        'rmssd':            g('HRV_RMSSD'),
        'nn50':             int(np.sum(np.abs(diff) > 50)),
        'pnn50':            g('HRV_pNN50'),
        'lf_power':         g('HRV_LF', 6),
        'hf_power':         g('HRV_HF', 6),
        'lf_hf_ratio':      g('HRV_LFHF'),
        'poincare_sd1':     g('HRV_SD1'),
        'poincare_sd2':     g('HRV_SD2'),
        'sample_entropy':   g('HRV_SampEn', 6),
        'dfa_alpha':        g('HRV_DFA_alpha1'),
    }
    if successive is not None and len(successive) == len(diff):
        d = diff[np.asarray(successive, dtype=bool)]
        out['successive_pairs'] = int(len(d))
        out['non_successive_pairs'] = int(len(diff) - len(d))
        if len(d) >= 2:
            nn50 = int(np.sum(np.abs(d) > 50))
            out.update({
                'rmssd':        safe(np.sqrt(np.mean(d ** 2)), 4),
                'nn50':         nn50,
                # same denominator as NeuroKit2's pNN50
                'pnn50':        safe(nn50 / (len(d) + 1) * 100, 4),
                'poincare_sd1': safe(np.sqrt(0.5) * np.std(d, ddof=1), 4),
            })
    return out


def analyze_ibi(df, col, time_col=None):
    """HRV from measured intervals."""
    metrics, plots = {}, {}
    try:
        times = beat_times_s(df[time_col]) if time_col in df.columns else None
        if times is None:
            ibi, removed = clean_ibi(df[col].values)
            t = None
        else:
            ibi, removed, t = clean_ibi(df[col].values, times)
        if len(ibi) < 30:
            return {'ibi_error': f'Only {len(ibi)} usable intervals; need at least 30.'}, {}
        metrics.update({'hrv_source': 'ibi', 'ibi_count': int(len(ibi)),
                        'ibi_removed': int(removed)})
        succ = successive_mask(ibi, t)
        metrics.update(hrv_from_ibi(ibi, succ))
        if succ is not None and metrics.get('non_successive_pairs'):
            metrics['ibi_gap_note'] = (
                f"{metrics['non_successive_pairs']} of "
                f"{metrics['successive_pairs'] + metrics['non_successive_pairs']} "
                'neighbouring intervals are separated by missing or removed beats. '
                'RMSSD, NN50, pNN50 and SD1 use only adjacent beats; the '
                'frequency-domain and nonlinear measures join the segments.')
        elif succ is None and time_col in df.columns:
            metrics['ibi_gap_note'] = (
                'The time column does not line up with the intervals, so gaps '
                'between beats could not be detected; all intervals are treated '
                'as consecutive.')
        if metrics['sdnn'] and metrics['poincare_sd2']:
            metrics['poincare_ratio'] = safe(metrics['poincare_sd1'] / max(metrics['poincare_sd2'], 1e-9), 4)
        if metrics['rmssd'] is not None:
            metrics['stress_index'] = safe(1.0 - min(metrics['rmssd'] / 100.0, 1.0), 4)

        if succ is not None:
            tb = t - t[0]
            if np.median(np.diff(t)) > 100:          # times given in ms
                tb = tb / 1000.0
            t_beats = tb.round(4).tolist()           # real times: gaps show
        else:
            t_beats = (np.cumsum(ibi) / 1000.0).round(4).tolist()
        plots['rr'] = {'t': ds(t_beats), 'y': ds([round(v, 3) for v in ibi.tolist()])}
        rr_n, rr_n1 = ibi[:-1], ibi[1:]
        if succ is not None:
            rr_n, rr_n1 = rr_n[succ], rr_n1[succ]
        step = max(1, len(rr_n) // MAX_PTS)
        plots['poincare'] = {'rr_n':  [safe(v) for v in rr_n[::step].tolist()],
                             'rr_n1': [safe(v) for v in rr_n1[::step].tolist()]}
        psd = rr_psd(ibi)
        if psd:
            psd.pop('_freqs'); psd.pop('_psd')
            plots['psd'] = psd
    except Exception as e:
        metrics['ibi_error'] = str(e)
        import traceback
        print(traceback.format_exc(), file=sys.stderr)
    return metrics, plots


def rr_psd(rr_ms):
    """Welch PSD of an RR series resampled to 4 Hz, for plotting (0–0.5 Hz)."""
    rr = np.asarray(rr_ms, dtype=float)
    rr = rr[~np.isnan(rr)]
    if len(rr) < 10:
        return None
    t_rr  = np.cumsum(rr) / 1000.0
    t_uni = np.arange(t_rr[0], t_rr[-1], 0.25)
    if len(t_uni) < 16:
        return None
    rr_uni = np.interp(t_uni, t_rr, rr)
    freqs, psd = sp.welch(rr_uni, fs=4.0, nperseg=min(256, len(rr_uni)))
    mask = freqs <= 0.5
    return {'freqs': [safe(f, 6) for f in freqs[mask].tolist()],
            'psd':   [safe(p, 8) for p in psd[mask].tolist()],
            'lf_band': [0.04, 0.15], 'hf_band': [0.15, 0.40],
            '_freqs': freqs, '_psd': psd}


# ══════════════════════════════════════════════════════════════════════════════
# SpO2
# ══════════════════════════════════════════════════════════════════════════════

def analyze_spo2(df, col, fs):
    metrics, plots = {}, {}
    try:
        raw        = clean_signal(pd.to_numeric(df[col], errors='coerce').values)
        interval_s = 1.0 / fs if fs > 0 else 1.0
        n          = len(raw)
        t_s        = [round(i * interval_s, 4) for i in range(n)]
        metrics.update({
            'spo2_mean':                 safe(np.mean(raw), 4),
            'spo2_min':                  safe(np.min(raw),  4),
            'spo2_max':                  safe(np.max(raw),  4),
            'spo2_desaturation_samples': int(np.sum(raw < 95)),
            'spo2_desaturation_pct':     safe(np.sum(raw < 95) / max(n,1)*100, 3),
        })
        plots['raw']  = {'t': ds(t_s), 'y': ds(to_list(pd.Series(raw)))}
        h_c, h_e = histogram(raw, bins=30)
        plots['hist'] = {'counts': h_c, 'edges': h_e}

        wt, wm = time_windows(raw, t_s)
        plots['windowed'] = {'spo2': {'t': wt, 'y': wm, 'label': 'SpO2 mean (%)'}}
    except Exception as e:
        metrics['spo2_error'] = str(e)
    return metrics, plots


# ══════════════════════════════════════════════════════════════════════════════
# Generic signal
# ══════════════════════════════════════════════════════════════════════════════

def analyze_generic(df, col, key, fs):
    metrics, plots = {}, {}
    try:
        raw        = clean_signal(pd.to_numeric(df[col], errors='coerce').values)
        interval_s = 1.0 / fs if fs > 0 else 1.0
        n          = len(raw)
        t_s        = [round(i * interval_s, 4) for i in range(n)]
        metrics.update({
            'mean': safe(np.mean(raw), 4), 'std':  safe(np.std(raw), 4),
            'min':  safe(np.min(raw),  4), 'max':  safe(np.max(raw), 4),
            'rms':  safe(np.sqrt(np.mean(raw**2)), 4),
        })
        plots['raw']  = {'t': ds(t_s), 'y': ds(to_list(pd.Series(raw)))}
        h_c, h_e = histogram(raw, bins=30)
        plots['hist'] = {'counts': h_c, 'edges': h_e}
        wt, wm = time_windows(raw, t_s)
        plots['windowed'] = {key: {'t': wt, 'y': wm, 'label': f'{key} mean'}}
    except Exception as e:
        metrics['error'] = str(e)
    return metrics, plots


# ══════════════════════════════════════════════════════════════════════════════
# Labels
# ══════════════════════════════════════════════════════════════════════════════

def analyze_labels(df, col):
    try:
        labels = df[col].astype(str).str.strip()
        counts = labels.value_counts().to_dict()
        return {
            'label_counts':  {k: int(v) for k, v in counts.items()},
            'unique_labels': list(counts.keys()),
            'dominant':      labels.value_counts().idxmax(),
        }
    except Exception:
        return {}


# ══════════════════════════════════════════════════════════════════════════════
# Cross-signal / combined plots
# ══════════════════════════════════════════════════════════════════════════════

def cross_signal_plots(df, col_map, fs, eda_plots, hr_plots):
    out  = {}
    interval_s = 1.0 / fs if fs > 0 else 1.0
    try:
        sigs = {}
        for sig in ('eda', 'hr', 'spo2', 'emg', 'temp', 'resp'):
            if sig in col_map:
                sigs[sig] = clean_signal(
                    pd.to_numeric(df[col_map[sig]], errors='coerce').values)

        keys    = list(sigs.keys())
        min_len = min(len(v) for v in sigs.values()) if sigs else 0
        if min_len < 10:
            return out
        for k in keys:
            sigs[k] = sigs[k][:min_len]

        t_s  = [round(i * interval_s, 4) for i in range(min_len)]
        step = max(1, min_len // MAX_PTS)
        idx  = list(range(0, min_len, step))

        def scatter(xa, ya, xl, yl):
            try: r, p = pearsonr(xa, ya)
            except: r, p = 0, 1
            return {'x': [safe(v) for v in xa], 'y': [safe(v) for v in ya],
                    'pearson_r': safe(r,4), 'p_value': safe(p,6),
                    'xlabel': xl, 'ylabel': yl}

        # Scatter plots
        if 'eda' in sigs and 'hr' in sigs:
            out['eda_vs_hr']   = scatter(sigs['eda'][idx], sigs['hr'][idx],
                                         'EDA (µS)', 'HR (BPM)')
        if 'eda' in sigs and 'spo2' in sigs:
            out['eda_vs_spo2'] = scatter(sigs['eda'][idx], sigs['spo2'][idx],
                                         'EDA (µS)', 'SpO2 (%)')
        if 'hr' in sigs and 'spo2' in sigs:
            out['hr_vs_spo2']  = scatter(sigs['hr'][idx], sigs['spo2'][idx],
                                         'HR (BPM)', 'SpO2 (%)')

        # SCL vs HR
        if eda_plots.get('scl') and 'hr' in sigs:
            scl_raw = clean_signal(
                pd.to_numeric(df[col_map['eda']], errors='coerce').values)
            ml   = min(len(scl_raw), len(sigs['hr']))
            step2 = max(1, ml // MAX_PTS)
            ix   = list(range(0, ml, step2))
            out['scl_vs_hr'] = scatter(scl_raw[ix], sigs['hr'][:ml][ix],
                                       'SCL (µS)', 'HR (BPM)')

        # ── Arousal Timeline: synchronized EDA + HR on same time axis ────────
        if 'eda' in sigs and 'hr' in sigs:
            eda_n = ds(to_list(pd.Series(sigs['eda'])))
            hr_n  = ds(to_list(pd.Series(sigs['hr'])))
            t_n   = ds([round(i*interval_s,4) for i in range(min_len)])
            out['arousal_timeline'] = {
                't': t_n, 'eda': eda_n, 'hr': hr_n,
            }

        # ── Stress Heatmap: time × signal matrix ─────────────────────────────
        hm_sigs = {k: sigs[k] for k in keys if k in ('eda','hr','spo2')}
        if len(hm_sigs) >= 2:
            # Divide each signal into N_WINDOWS bins, normalise 0–1
            hm_labels = list(hm_sigs.keys())
            hm_matrix = []
            for sig_k in hm_labels:
                arr = hm_sigs[sig_k]
                splits = np.array_split(arr, N_WINDOWS)
                means  = [float(np.nanmean(s)) for s in splits]
                mn, mx = min(means), max(means)
                rng    = mx - mn if mx != mn else 1.0
                hm_matrix.append([safe((v-mn)/rng, 4) for v in means])
            out['stress_heatmap'] = {
                'matrix':    hm_matrix,       # [n_signals][n_windows]
                'sig_labels':hm_labels,
                'n_windows': N_WINDOWS,
            }

        # ── Full correlation matrix ───────────────────────────────────────────
        mat_keys = [k for k in keys if len(sigs[k]) == min_len]
        if len(mat_keys) >= 2:
            mat_data = np.column_stack([sigs[k][:min_len] for k in mat_keys])
            corr = np.corrcoef(mat_data.T)
            out['correlation'] = {
                'labels': mat_keys,
                'matrix': [[safe(corr[i,j],4) for j in range(len(mat_keys))]
                           for i in range(len(mat_keys))],
            }

    except Exception as e:
        out['cross_error'] = str(e)
        import traceback
        print(traceback.format_exc(), file=sys.stderr)
    return out


# ══════════════════════════════════════════════════════════════════════════════
# PCA
# ══════════════════════════════════════════════════════════════════════════════

def run_pca(df, col_map):
    result = {}
    try:
        signal_keys = [k for k in col_map if k not in ('time','label','ibi')]
        if len(signal_keys) < 2:
            return {'pca_error': 'Need ≥ 2 numeric signal columns'}
        data = pd.DataFrame({
            k: pd.to_numeric(df[col_map[k]], errors='coerce').values
            for k in signal_keys
        }).dropna()
        if len(data) < 10:
            return {'pca_error': 'Not enough rows after NaN removal'}
        scaled     = StandardScaler().fit_transform(data)
        pca        = PCA()
        components = pca.fit_transform(scaled)
        explained  = pca.explained_variance_ratio_
        loadings   = pca.components_.T
        step = max(1, len(components) // MAX_PTS)
        idx  = list(range(0, len(components), step))
        result.update({
            'labels':                  signal_keys,
            'explained':               [safe(v*100,2) for v in explained],
            'loadings':                [[safe(loadings[i,j],4) for j in range(loadings.shape[1])]
                                        for i in range(loadings.shape[0])],
            'pc1':                     [safe(components[i,0],4) for i in idx],
            'pc2':                     ([safe(components[i,1],4) for i in idx]
                                        if components.shape[1] > 1 else []),
            'pca_n_components':        len(explained),
            'pca_explained_variance':  [safe(v*100,2) for v in explained],
            'corr_matrix':             [[safe(data.corr().values[i,j],4)
                                         for j in range(len(signal_keys))]
                                        for i in range(len(signal_keys))],
        })
    except Exception as e:
        result['pca_error'] = str(e)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# Emotion
# ══════════════════════════════════════════════════════════════════════════════

def compute_emotion(metrics):
    arousal, valence, stress = 0.5, 0.0, 0.5

    eda = metrics.get('eda') or {}
    hr  = metrics.get('hr') or {}
    sp  = metrics.get('spo2') or {}

    if eda and 'eda_error' not in eda:
        ai      = eda.get('arousal_index')
        ai      = 0.5 if ai is None else ai
        arousal = 0.3 + 0.6 * ai
        stress += 0.3 * ai

    if hr and 'hr_error' not in hr:
        mean_hr = hr.get('mean_hr')
        mean_hr = 70 if mean_hr is None else mean_hr
        rmssd   = hr.get('rmssd') or hr.get('hr_variability_std') or 50
        hr_f    = min(max((mean_hr - 60) / 60., 0), 1.)
        hrv_f   = 1. - min(rmssd / 100., 1.)
        # LF/HF: high ratio → sympathetic dominance → stress
        lf_hf   = hr.get('lf_hf_ratio') or 1.0
        lf_hf_f = min(lf_hf / 5.0, 1.0)
        arousal = (arousal + 0.3 * hr_f) / 1.2
        stress  = (stress  + 0.4 * hrv_f + 0.2 * lf_hf_f) / 1.6
        valence = 0.5 - hrv_f

    if sp and 'spo2_error' not in sp:
        d_f     = min((sp.get('spo2_desaturation_pct') or 0) / 10., 1.)
        stress  = (stress + 0.3 * d_f) / 1.3
        valence -= 0.2 * d_f

    arousal = float(np.clip(arousal, 0, 1))
    valence = float(np.clip(valence, -1, 1))
    stress  = float(np.clip(stress,  0, 1))

    if   arousal > 0.6 and valence >  0.1: label = 'Excited / Happy'
    elif arousal > 0.6 and valence < -0.1: label = 'Stressed / Anxious'
    elif arousal < 0.4 and valence >  0.1: label = 'Calm / Relaxed'
    elif arousal < 0.4 and valence < -0.1: label = 'Sad / Bored'
    else:                                   label = 'Neutral'

    return {'arousal': round(arousal,3), 'valence': round(valence,3),
            'stress_index': round(stress,3), 'emotion_label': label}


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    input_path      = sys.argv[1]
    session_id      = sys.argv[2]
    claude_map_json = sys.argv[3] if len(sys.argv) > 3 else '{}'
    selected_json   = sys.argv[4] if len(sys.argv) > 4 else '[]'

    try:    claude_map = json.loads(claude_map_json)
    except: claude_map = {}
    try:    selected = set(json.loads(selected_json))
    except: selected = set()

    try:
        df = pd.read_csv(input_path)
    except Exception as e:
        print(json.dumps({'error': f'Failed to read CSV: {e}'})); sys.exit(1)

    df.columns = [c.strip() for c in df.columns]
    col_map    = build_col_map(df, claude_map)

    if not col_map:
        print(json.dumps({'error': 'No recognizable signal columns found.'}))
        sys.exit(1)

    fs = infer_fs(df, col_map.get('time',''), default=64)
    print(f'[analyze] fs={fs}  col_map={col_map}  selected={selected}',
          file=sys.stderr)

    out = {
        'session_id':      session_id,
        'rows':            len(df),
        'columns_detected':col_map,
        'sampling_rate':   fs,
        'metrics':         {},
        'plots':           {},
        'available_plots': [],
        'cross_plots':     {},
    }

    interval_s = 1.0 / fs if fs > 0 else 1.0

    # time axis
    if 'time' in col_map:
        out['plots']['time'] = ds(to_list(df[col_map['time']]))
    else:
        out['plots']['time'] = [round(i*interval_s,4)
                                for i in range(min(len(df), MAX_PTS))]

    out['available_plots'].append('raw_overview')

    if 'label' in col_map:
        out['metrics']['labels'] = analyze_labels(df, col_map['label'])

    # ── EDA ────────────────────────────────────────────────────────────────────
    eda_plots_ref = {}
    if 'eda' in col_map:
        if 'eda' in selected:
            m, p = analyze_eda(df, col_map['eda'], fs)
            out['metrics']['eda'] = m
            out['plots']['eda']   = p
            eda_plots_ref         = p
            # Offer only the plots this recording could actually produce
            out['available_plots'] += eda_plots_available(p)
        else:
            out['available_plots'] += list(EDA_PLOT_KEYS)

    # ── HR ─────────────────────────────────────────────────────────────────────
    if 'hr' in col_map:
        for p in ['hr_raw','hr_smoothed','hr_rr','hr_hist','hr_poincare',
                  'hr_psd','hr_windowed_hr','hr_windowed_rr',
                  'hr_windowed_sdnn','hr_windowed_rmssd',
                  'hr_windowed_nn50','hr_windowed_pnn50']:
            out['available_plots'].append(p)
        if 'hr' in selected:
            m, p = analyze_hr(df, col_map['hr'], fs)
            out['metrics']['hr'] = m
            out['plots']['hr']   = p

    # ── HRV from measured beat intervals (overrides HR-derived HRV) ────────────
    if 'ibi' in col_map and 'hr' in selected:
        m, p = analyze_ibi(df, col_map['ibi'], col_map.get('time'))
        if 'ibi_error' in m:
            out['metrics'].setdefault('hr', {})['ibi_error'] = m['ibi_error']
        else:
            hr_m = out['metrics'].setdefault('hr', {})
            for k in ('hrv_note', 'hr_variability_std', 'hr_variability_note'):
                hr_m.pop(k, None)
            hr_m.update(m)
            if 'mean_hr' not in hr_m:
                hr_m['mean_hr'] = m['mean_hr_from_ibi']
            out['plots'].setdefault('hr', {}).update(p)
            for pid in ('hr_poincare', 'hr_psd', 'hr_rr'):
                if pid not in out['available_plots']:
                    out['available_plots'].append(pid)

    # ── SpO2 ───────────────────────────────────────────────────────────────────
    if 'spo2' in col_map:
        out['available_plots'] += ['spo2_raw','spo2_hist','spo2_windowed']
        if 'spo2' in selected:
            m, p = analyze_spo2(df, col_map['spo2'], fs)
            out['metrics']['spo2'] = m
            out['plots']['spo2']   = p

    # ── Generic ────────────────────────────────────────────────────────────────
    for sig in ['emg','eeg','temp','resp','accel']:
        if sig in col_map:
            out['available_plots'] += [f'{sig}_raw', f'{sig}_hist',
                                       f'{sig}_windowed']
            if sig in selected:
                m, p = analyze_generic(df, col_map[sig], sig, fs)
                out['metrics'][sig] = m
                out['plots'][sig]   = p

    # ── Cross-signal ────────────────────────────────────────────────────────────
    sigs_sel = [s for s in ('eda','hr','spo2','emg','temp','resp') if s in selected]
    if len(sigs_sel) >= 2 or ('eda' in selected and 'hr' in selected):
        cp = cross_signal_plots(df, col_map, fs, eda_plots_ref,
                                out['plots'].get('hr',{}))
        out['cross_plots'] = cp
        for k in cp:
            if k.endswith('_error'):
                continue
            pid = f'cross_{k}' if k != 'correlation' else 'correlation'
            if pid not in out['available_plots']:
                out['available_plots'].append(pid)

    # ── Emotion ─────────────────────────────────────────────────────────────────
    if 'emotion' in selected:
        em = compute_emotion(out['metrics'])
        out['metrics']['emotion'] = em
        out['plots']['emotion']   = em
        out['available_plots'].append('emotion_circumplex')

    # ── PCA ─────────────────────────────────────────────────────────────────────
    if 'pca' in selected:
        pca_r = run_pca(df, col_map)
        out['metrics']['pca'] = pca_r
        out['plots']['pca']   = pca_r
        if 'pca_error' not in pca_r:
            out['available_plots'] += ['pca_biplot','pca_scree']

    # ── Raw overview traces ──────────────────────────────────────────────────────
    out['plots']['overview_traces'] = {}
    for sig, col in col_map.items():
        if sig in ('time','label','ibi'):
            continue
        out['plots']['overview_traces'][sig] = ds(
            to_list(pd.to_numeric(df[col], errors='coerce')))

    print(json.dumps(out))


if __name__ == '__main__':
    main()
