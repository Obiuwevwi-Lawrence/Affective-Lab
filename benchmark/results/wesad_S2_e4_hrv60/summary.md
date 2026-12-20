# Affective Lab benchmark results

Generated 2026-12-20 14:10.

## Data

- Subjects: 1 (S2_E4_Data)
- EDA windows: 131 of 60.0 s
- HRV windows: 13 of 60.0 s (beat coverage ≥ 80%)
- HR-vs-IBI windows: 13

> **Short HRV windows (60 s).** LF power (0.04–0.15 Hz) and LF/HF need at least about 2 minutes of data, so treat those rows as unreliable. Time-domain and Poincaré metrics are usable on ultra-short windows.

## Settings

- SCR minimum amplitude for every tool: 0.01 µS
- BioSPPy input resampled to 16 Hz (its fixed 5 Hz low-pass needs a higher rate)
- HRV tools receive identical beat intervals, cleaned once with the app's filter (300–2000 ms, ±20 % of the local median)
- Statistics: Spearman ρ, Lin's CCC, MAE (and as % of the reference mean), Bland–Altman bias with 95 % limits of agreement (test − reference)

## Software versions

- python: 3.13.18
- numpy: 2.5.3
- pandas: 3.0.5
- neurokit2: 0.3.0
- biosppy: 2.1.2
- hrv-analysis: 1.0.6
- affective_lab_commit: 9281ae3

## EDA: Affective Lab vs NeuroKit2 default

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.895 | 0.897 | 0.086 | 15.7 | -0.086 [-0.443, 0.271] |
| SCR count | 131 | 0.702 | 0.389 | 3.863 | 361.4 | 3.847 [-2.135, 9.829] |
| Mean SCR amplitude (µS) | 47 | 0.803 | 0.540 | 0.119 | 44.9 | -0.109 [-0.373, 0.154] |
| Mean SCR rise time (s) | 47 | 0.023 | 0.030 | 0.994 | 75.7 | 0.869 [-1.120, 2.859] |

## EDA: Affective Lab vs BioSPPy

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.903 | 0.916 | 0.067 | 12.9 | -0.059 [-0.384, 0.265] |
| SCR count | 131 | 0.936 | 0.903 | 1.092 | 24.2 | 0.405 [-3.032, 3.841] |
| Mean SCR amplitude (µS) | 106 | 0.925 | 0.593 | 0.033 | 42.9 | 0.012 [-0.142, 0.165] |
| Mean SCR rise time (s) | 106 | 0.340 | 0.227 | 0.810 | 31.2 | -0.452 [-2.598, 1.695] |

## EDA baseline: NeuroKit2 vs BioSPPy

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.993 | 0.996 | 0.031 | 5.9 | 0.027 [-0.037, 0.091] |
| SCR count | 131 | 0.633 | 0.362 | 3.443 | 76.3 | -3.443 [-8.831, 1.945] |
| Mean SCR amplitude (µS) | 47 | 0.473 | 0.075 | 0.150 | 121.7 | 0.142 [-0.238, 0.522] |
| Mean SCR rise time (s) | 47 | 0.351 | 0.124 | 1.225 | 49.1 | -1.182 [-2.640, 0.275] |

## EDA sampling rate: Affective Lab at 2 Hz vs original rate

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.966 | 0.970 | 0.034 | 7.4 | 0.028 [-0.166, 0.221] |
| SCR count | 131 | 0.955 | 0.876 | 1.023 | 20.8 | -0.931 [-4.310, 2.448] |
| Mean SCR amplitude (µS) | 108 | 0.963 | 0.845 | 0.018 | 20.8 | -0.009 [-0.109, 0.091] |
| Mean SCR rise time (s) | 108 | 0.657 | 0.624 | 0.763 | 34.2 | 0.674 [-0.974, 2.322] |

## EDA sampling rate: Affective Lab at 1 Hz vs original rate

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.925 | 0.938 | 0.050 | 10.9 | 0.045 [-0.232, 0.322] |
| SCR count | 131 | 0.913 | 0.615 | 1.939 | 39.4 | -1.863 [-7.221, 3.496] |
| Mean SCR amplitude (µS) | 106 | 0.922 | 0.592 | 0.033 | 37.6 | -0.016 [-0.169, 0.136] |
| Mean SCR rise time (s) | 106 | 0.566 | 0.251 | 1.961 | 87.8 | 1.903 [-0.201, 4.007] |

## HRV: Affective Lab vs hrv-analysis (same beat intervals)

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| SDNN (ms) | 13 | 1.000 | 1.000 | 0.014 | 0.0 | 0.007 [-0.031, 0.045] |
| RMSSD (ms) | 13 | 0.995 | 1.000 | 0.045 | 0.1 | -0.002 [-0.125, 0.121] |
| pNN50 (%) | 13 | 1.000 | 0.998 | 0.562 | 1.6 | -0.562 [-0.848, -0.276] |
| LF power (ms²) | 13 | 0.709 | 0.786 | 454.609 | 37.5 | -297.094 [-1176, 581.591] |
| HF power (ms²) | 13 | 0.934 | 0.810 | 310.570 | 30.8 | 230.647 [-364.030, 825.324] |
| LF/HF | 13 | 0.588 | 0.273 | 0.836 | 57.3 | -0.758 [-2.081, 0.565] |
| SD1 (ms) | 13 | 0.995 | 1.000 | 0.032 | 0.1 | -0.002 [-0.089, 0.086] |
| SD2 (ms) | 13 | 1.000 | 0.999 | 0.480 | 0.6 | 0.129 [-1.331, 1.589] |
| Sample entropy | 10 | 0.951 | 0.996 | 0.026 | 1.2 | 0.026 [-0.059, 0.111] |

## HRV approximation: from averaged heart rate vs from measured beat intervals

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| SDNN (ms) | 13 | 0.253 | 0.072 | 48.719 | 74.2 | -48.719 [-84.231, -13.207] |
| RMSSD (ms) | 13 | 0.159 | 0.002 | 61.903 | 97.7 | -61.903 [-83.298, -40.508] |
| pNN50 (%) | 13 | – | 0.000 | 34.735 | 100.0 | -34.735 [-51.845, -17.625] |
| LF/HF | 13 | 0.423 | 0.001 | 217.801 | 31033 | 217.801 [-477.496, 913.099] |
