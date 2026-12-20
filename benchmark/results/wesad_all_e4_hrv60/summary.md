# Affective Lab benchmark results

Generated 2026-12-20 22:18.

## Data

- Subjects: 15 (S10_E4_Data, S11_E4_Data, S13_E4_Data, S14_E4_Data, S15_E4_Data, S16_E4_Data, S17_E4_Data, S2_E4_Data, S3_E4_Data, S4_E4_Data, S5_E4_Data, S6_E4_Data, S7_E4_Data, S8_E4_Data, S9_E4_Data)
- EDA windows: 1774 of 60.0 s
- HRV windows: 161 of 60.0 s (beat coverage ≥ 80%)
- HR-vs-IBI windows: 161

> **Short HRV windows (60 s).** LF power (0.04–0.15 Hz) and LF/HF need at least about 2 minutes of data, so treat those rows as unreliable. Time-domain and Poincaré metrics are usable on ultra-short windows.

## Settings

- SCR minimum amplitude for every tool: 0.01 µS
- BioSPPy input resampled to 16 Hz (its fixed 5 Hz low-pass needs a higher rate)
- HRV tools receive identical beat intervals, cleaned once with the app's filter (300–2000 ms, ±20 % of the local median); this comparison joins intervals across gaps, as the reference tools do
- The app itself computes RMSSD, pNN50 and SD1 from adjacent beats only; the "HRV gaps" table shows how much that changes them
- Statistics: Spearman ρ, Lin's CCC, MAE (and as % of the reference mean), Bland–Altman bias with 95 % limits of agreement (test − reference)

## Software versions

- python: 3.13.18
- numpy: 2.5.3
- pandas: 3.0.5
- neurokit2: 0.3.0
- biosppy: 2.2.4
- hrv-analysis: 1.0.6
- affective_lab_commit: f13daf6

## EDA: Affective Lab vs NeuroKit2 default

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 1774 | 0.992 | 0.978 | 0.153 | 8.1 | -0.153 [-1.060, 0.753] |
| SCR count | 1774 | 0.757 | 0.431 | 3.668 | 252.0 | 3.650 [-4.583, 11.883] |
| Mean SCR amplitude (µS) | 727 | 0.792 | 0.625 | 0.098 | 43.4 | -0.082 [-0.319, 0.154] |
| Mean SCR rise time (s) | 727 | 0.159 | 0.121 | 0.645 | 56.4 | 0.480 [-0.894, 1.854] |

## EDA: Affective Lab vs BioSPPy

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 1774 | 0.992 | 0.981 | 0.133 | 7.1 | -0.121 [-0.961, 0.718] |
| SCR count | 1774 | 0.939 | 0.862 | 1.473 | 34.4 | 0.829 [-4.235, 5.893] |
| Mean SCR amplitude (µS) | 1253 | 0.923 | 0.838 | 0.030 | 30.9 | -0.000 [-0.128, 0.127] |
| Mean SCR rise time (s) | 1250 | 0.390 | 0.238 | 0.800 | 32.9 | -0.700 [-2.534, 1.134] |

## EDA baseline: NeuroKit2 vs BioSPPy

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 1774 | 0.998 | 1.000 | 0.037 | 2.0 | 0.032 [-0.079, 0.143] |
| SCR count | 1774 | 0.729 | 0.494 | 2.848 | 66.6 | -2.821 [-8.684, 3.042] |
| Mean SCR amplitude (µS) | 728 | 0.734 | 0.521 | 0.106 | 74.9 | 0.084 [-0.199, 0.367] |
| Mean SCR rise time (s) | 728 | 0.219 | 0.070 | 1.227 | 52.3 | -1.201 [-2.992, 0.589] |

## EDA sampling rate: Affective Lab at 2 Hz vs original rate

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 1774 | 0.998 | 0.991 | 0.072 | 4.1 | -0.033 [-0.591, 0.526] |
| SCR count | 1774 | 0.978 | 0.856 | 1.332 | 26.1 | -1.260 [-6.034, 3.514] |
| Mean SCR amplitude (µS) | 1253 | 0.970 | 0.933 | 0.019 | 19.8 | -0.003 [-0.083, 0.078] |
| Mean SCR rise time (s) | 1226 | 0.519 | 0.399 | 0.541 | 31.4 | 0.457 [-0.569, 1.482] |

## EDA sampling rate: Affective Lab at 1 Hz vs original rate

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 1774 | 0.994 | 0.955 | 0.173 | 9.9 | -0.123 [-1.274, 1.028] |
| SCR count | 1774 | 0.949 | 0.613 | 2.374 | 46.5 | -2.340 [-9.381, 4.700] |
| Mean SCR amplitude (µS) | 1207 | 0.930 | 0.871 | 0.029 | 28.8 | -0.008 [-0.118, 0.102] |
| Mean SCR rise time (s) | 1131 | 0.365 | 0.103 | 1.232 | 72.0 | 1.216 [0.072, 2.361] |

## HRV: Affective Lab vs hrv-analysis (same beat intervals)

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| SDNN (ms) | 161 | 1.000 | 1.000 | 0.026 | 0.0 | 0.002 [-0.068, 0.071] |
| RMSSD (ms) | 161 | 1.000 | 1.000 | 0.069 | 0.1 | 0.001 [-0.172, 0.174] |
| pNN50 (%) | 161 | 1.000 | 0.999 | 0.519 | 1.6 | -0.519 [-1.176, 0.138] |
| LF power (ms²) | 161 | 0.904 | 0.668 | 780.942 | 39.4 | -680.969 [-2862, 1500] |
| HF power (ms²) | 161 | 0.925 | 0.855 | 324.926 | 36.5 | 257.618 [-510.934, 1026] |
| LF/HF | 161 | 0.858 | 0.465 | 1.772 | 54.7 | -1.609 [-6.369, 3.151] |
| SD1 (ms) | 161 | 1.000 | 1.000 | 0.049 | 0.1 | 0.001 [-0.122, 0.124] |
| SD2 (ms) | 161 | 0.999 | 0.999 | 0.642 | 0.8 | -0.188 [-2.094, 1.717] |
| Sample entropy | 140 | 0.936 | 0.940 | 0.055 | 3.0 | 0.036 [-0.343, 0.415] |

## HRV gaps: Affective Lab adjacent beats only vs joined across gaps

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| RMSSD (ms) | 161 | 0.995 | 0.994 | 1.037 | 1.8 | -0.825 [-4.794, 3.143] |
| pNN50 (%) | 161 | 0.998 | 0.998 | 0.600 | 1.9 | -0.368 [-2.057, 1.322] |
| SD1 (ms) | 161 | 0.995 | 0.994 | 0.754 | 1.8 | -0.601 [-3.486, 2.283] |

## HRV approximation: from averaged heart rate vs from measured beat intervals

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| SDNN (ms) | 161 | 0.169 | 0.025 | 50.994 | 77.4 | -49.830 [-97.186, -2.474] |
| RMSSD (ms) | 161 | 0.300 | 0.004 | 57.032 | 97.6 | -57.032 [-97.197, -16.867] |
| pNN50 (%) | 161 | – | 0.000 | 31.198 | 100.0 | -31.198 [-63.720, 1.325] |
| LF/HF | 161 | 0.181 | 0.000 | 323.638 | 19846 | 323.638 [-835.081, 1482] |
