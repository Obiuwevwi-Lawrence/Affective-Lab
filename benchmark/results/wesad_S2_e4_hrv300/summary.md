# Affective Lab benchmark results

Generated 2026-12-20 14:04.

## Data

- Subjects: 1 (S2_E4_Data)
- EDA windows: 131 of 60.0 s
- HRV windows: 1 of 300.0 s (beat coverage ≥ 80%)
- HR-vs-IBI windows: 1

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
- affective_lab_commit: e1be495

## EDA: Affective Lab vs NeuroKit2 default

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.895 | 0.897 | 0.086 | 15.7 | -0.086 [-0.443, 0.271] |
| SCR count | 131 | 0.690 | 0.322 | 0.855 | 80.0 | -0.855 [-4.462, 2.752] |
| Mean SCR amplitude (µS) | 22 | 0.521 | 0.504 | 0.191 | 51.0 | 0.066 [-0.436, 0.568] |
| Mean SCR rise time (s) | 22 | 0.322 | 0.223 | 1.085 | 88.1 | 0.839 [-3.098, 4.777] |

## EDA: Affective Lab vs BioSPPy

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.903 | 0.916 | 0.067 | 12.9 | -0.059 [-0.384, 0.265] |
| SCR count | 131 | 0.491 | 0.073 | 4.298 | 95.3 | -4.298 [-10.954, 2.359] |
| Mean SCR amplitude (µS) | 22 | 0.080 | 0.002 | 0.300 | 192.4 | 0.285 [-0.299, 0.869] |
| Mean SCR rise time (s) | 22 | 0.269 | 0.267 | 1.397 | 57.9 | -0.342 [-4.300, 3.616] |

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
| SCR count | 131 | 0.743 | 0.666 | 0.260 | 121.4 | 0.260 [-0.896, 1.415] |
| Mean SCR amplitude (µS) | 22 | 0.588 | 0.569 | 0.213 | 48.4 | -0.029 [-0.554, 0.497] |
| Mean SCR rise time (s) | 22 | 0.198 | 0.163 | 2.444 | 118.0 | 1.830 [-5.116, 8.777] |

## EDA sampling rate: Affective Lab at 1 Hz vs original rate

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| Mean SCL (µS) | 131 | 0.925 | 0.938 | 0.050 | 10.9 | 0.045 [-0.232, 0.322] |
| SCR count | 131 | 0.598 | 0.470 | 0.466 | 217.9 | 0.450 [-1.272, 2.173] |
| Mean SCR amplitude (µS) | 21 | 0.348 | 0.233 | 0.228 | 50.6 | -0.142 [-0.674, 0.389] |
| Mean SCR rise time (s) | 21 | 0.103 | 0.159 | 2.730 | 127.9 | 2.135 [-2.205, 6.475] |

## HRV: Affective Lab vs hrv-analysis (same beat intervals)

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| SDNN (ms) | 1 | – | – | – | – | – [–, –] |
| RMSSD (ms) | 1 | – | – | – | – | – [–, –] |
| pNN50 (%) | 1 | – | – | – | – | – [–, –] |
| LF power (ms²) | 1 | – | – | – | – | – [–, –] |
| HF power (ms²) | 1 | – | – | – | – | – [–, –] |
| LF/HF | 1 | – | – | – | – | – [–, –] |
| SD1 (ms) | 1 | – | – | – | – | – [–, –] |
| SD2 (ms) | 1 | – | – | – | – | – [–, –] |
| Sample entropy | 1 | – | – | – | – | – [–, –] |

## HRV approximation: from averaged heart rate vs from measured beat intervals

| Metric | n | Spearman ρ | CCC | MAE | MAE % | Bias [95 % LoA] |
|---|---|---|---|---|---|---|
| SDNN (ms) | 1 | – | – | – | – | – [–, –] |
| RMSSD (ms) | 1 | – | – | – | – | – [–, –] |
| pNN50 (%) | 1 | – | – | – | – | – [–, –] |
| LF/HF | 1 | – | – | – | – | – [–, –] |
