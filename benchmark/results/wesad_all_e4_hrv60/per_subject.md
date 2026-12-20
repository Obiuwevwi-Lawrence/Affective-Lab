# Per-subject agreement

Statistics are computed within each subject (at least 5 paired windows), then summarised across subjects as median [interquartile range]. Pooled results over all windows are in summary.md.

CCC within one subject can be low even when tools agree well, if that subject's values hardly change (little variance to agree on). Read it together with MAE %.

## EDA: Affective Lab vs NeuroKit2 default

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| Mean SCL (µS) | 15 | 0.98 [0.92, 0.99] | 0.97 [0.91, 0.99] | 5.61 [3.81, 8.75] |
| SCR count | 15 | 0.74 [0.70, 0.81] | 0.39 [0.33, 0.59] | 269.74 [170.41, 356.07] |
| Mean SCR amplitude (µS) | 15 | 0.77 [0.59, 0.80] | 0.54 [0.40, 0.68] | 41.42 [35.83, 50.82] |
| Mean SCR rise time (s) | 15 | 0.18 [0.09, 0.30] | 0.11 [0.04, 0.22] | 55.71 [44.63, 85.09] |

## EDA: Affective Lab vs BioSPPy

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| Mean SCL (µS) | 15 | 0.98 [0.92, 0.99] | 0.97 [0.93, 1.00] | 5.17 [3.87, 7.58] |
| SCR count | 15 | 0.92 [0.89, 0.94] | 0.89 [0.84, 0.91] | 32.51 [28.63, 36.21] |
| Mean SCR amplitude (µS) | 15 | 0.89 [0.85, 0.93] | 0.75 [0.68, 0.83] | 32.50 [25.69, 36.30] |
| Mean SCR rise time (s) | 15 | 0.30 [0.26, 0.45] | 0.19 [0.14, 0.27] | 33.13 [32.20, 34.83] |

## EDA baseline: NeuroKit2 vs BioSPPy

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| Mean SCL (µS) | 15 | 0.99 [0.99, 1.00] | 1.00 [1.00, 1.00] | 2.86 [1.98, 3.82] |
| SCR count | 15 | 0.70 [0.65, 0.79] | 0.48 [0.36, 0.62] | 65.78 [57.32, 76.20] |
| Mean SCR amplitude (µS) | 15 | 0.62 [0.50, 0.69] | 0.40 [0.30, 0.56] | 64.89 [51.10, 112.56] |
| Mean SCR rise time (s) | 15 | 0.26 [0.15, 0.34] | 0.08 [0.03, 0.11] | 53.72 [49.51, 59.57] |

## EDA sampling rate: Affective Lab at 2 Hz vs original rate

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| Mean SCL (µS) | 15 | 1.00 [0.98, 1.00] | 0.99 [0.97, 1.00] | 2.01 [1.30, 3.69] |
| SCR count | 15 | 0.96 [0.95, 0.97] | 0.90 [0.83, 0.94] | 23.49 [19.47, 28.27] |
| Mean SCR amplitude (µS) | 15 | 0.96 [0.95, 0.97] | 0.91 [0.88, 0.93] | 19.53 [16.67, 22.58] |
| Mean SCR rise time (s) | 15 | 0.52 [0.36, 0.60] | 0.42 [0.28, 0.44] | 30.38 [28.89, 33.28] |

## EDA sampling rate: Affective Lab at 1 Hz vs original rate

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| Mean SCL (µS) | 15 | 0.98 [0.94, 1.00] | 0.94 [0.89, 0.97] | 5.88 [3.50, 11.45] |
| SCR count | 15 | 0.92 [0.89, 0.95] | 0.66 [0.52, 0.79] | 40.17 [39.73, 48.40] |
| Mean SCR amplitude (µS) | 15 | 0.90 [0.88, 0.92] | 0.79 [0.71, 0.88] | 29.78 [25.07, 33.79] |
| Mean SCR rise time (s) | 15 | 0.26 [0.19, 0.38] | 0.09 [0.04, 0.12] | 71.85 [65.06, 75.55] |

## HRV: Affective Lab vs hrv-analysis (same beat intervals)

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| SDNN (ms) | 12 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.03 [0.03, 0.04] |
| RMSSD (ms) | 12 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.11 [0.08, 0.14] |
| pNN50 (%) | 12 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.57 [1.49, 1.68] |
| LF power (ms²) | 12 | 0.84 [0.75, 0.91] | 0.63 [0.59, 0.72] | 38.72 [37.55, 41.95] |
| HF power (ms²) | 12 | 0.77 [0.66, 0.85] | 0.72 [0.68, 0.83] | 31.64 [28.59, 37.61] |
| LF/HF | 12 | 0.75 [0.58, 0.88] | 0.36 [0.27, 0.57] | 55.18 [47.32, 57.49] |
| SD1 (ms) | 12 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.11 [0.08, 0.14] |
| SD2 (ms) | 12 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.66 [0.62, 0.77] |
| Sample entropy | 11 | 0.95 [0.90, 1.00] | 0.99 [0.92, 1.00] | 1.70 [0.69, 4.44] |

## HRV gaps: Affective Lab adjacent beats only vs joined across gaps

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| RMSSD (ms) | 12 | 0.99 [0.96, 1.00] | 0.99 [0.97, 1.00] | 1.78 [1.03, 2.84] |
| pNN50 (%) | 12 | 0.99 [0.98, 1.00] | 0.99 [0.99, 1.00] | 2.08 [1.59, 2.47] |
| SD1 (ms) | 12 | 0.98 [0.96, 0.99] | 0.99 [0.96, 1.00] | 1.81 [1.06, 2.91] |

## HRV approximation: from averaged heart rate vs from measured beat intervals

| Metric | Subjects | Spearman ρ | CCC | MAE % |
|---|---|---|---|---|
| SDNN (ms) | 12 | 0.08 [-0.14, 0.33] | -0.01 [-0.04, 0.07] | 77.77 [74.06, 79.92] |
| RMSSD (ms) | 12 | 0.28 [0.13, 0.50] | 0.00 [-0.00, 0.00] | 97.64 [97.28, 97.76] |
| pNN50 (%) | 12 | – | 0.00 [0.00, 0.00] | 100.00 [100.00, 100.00] |
| LF/HF | 12 | 0.18 [-0.04, 0.30] | 0.00 [-0.00, 0.00] | 15308.07 [10687.16, 22578.05] |

## CCC for each subject

### EDA: Affective Lab vs NeuroKit2 default

| Subject | Mean SCL (µS) | SCR count | Mean SCR amplitude (µS) | Mean SCR rise time (s) |
|---|---|---|---|---|
| S10_E4_Data | 1.00 | 0.51 | 0.77 | 0.01 |
| S11_E4_Data | 0.97 | 0.36 | 0.35 | 0.10 |
| S13_E4_Data | 0.88 | 0.27 | 0.43 | 0.27 |
| S14_E4_Data | 0.73 | 0.39 | 0.37 | 0.12 |
| S15_E4_Data | 1.00 | 0.63 | 0.52 | 0.10 |
| S16_E4_Data | 1.00 | 0.79 | 0.71 | 0.11 |
| S17_E4_Data | 0.98 | 0.33 | 0.25 | -0.02 |
| S2_E4_Data | 0.90 | 0.39 | 0.44 | 0.18 |
| S3_E4_Data | 0.97 | 0.55 | 0.62 | 0.28 |
| S4_E4_Data | 1.00 | 0.78 | 0.86 | 0.04 |
| S5_E4_Data | 0.98 | 0.43 | 0.55 | 0.11 |
| S6_E4_Data | 0.94 | 0.29 | 0.65 | 0.45 |
| S7_E4_Data | 0.85 | 0.32 | 0.32 | 0.25 |
| S8_E4_Data | 0.99 | 0.72 | 0.77 | 0.05 |
| S9_E4_Data | 0.93 | 0.21 | 0.54 | -0.02 |

### EDA: Affective Lab vs BioSPPy

| Subject | Mean SCL (µS) | SCR count | Mean SCR amplitude (µS) | Mean SCR rise time (s) |
|---|---|---|---|---|
| S10_E4_Data | 1.00 | 0.89 | 0.75 | 0.29 |
| S11_E4_Data | 0.97 | 0.84 | 0.78 | 0.17 |
| S13_E4_Data | 0.90 | 0.58 | 0.73 | 0.08 |
| S14_E4_Data | 0.80 | 0.85 | 0.82 | 0.19 |
| S15_E4_Data | 1.00 | 0.93 | 0.72 | 0.16 |
| S16_E4_Data | 1.00 | 0.90 | 0.63 | 0.13 |
| S17_E4_Data | 0.99 | 0.84 | 0.66 | 0.26 |
| S2_E4_Data | 0.92 | 0.90 | 0.71 | 0.25 |
| S3_E4_Data | 0.97 | 0.86 | 0.92 | 0.29 |
| S4_E4_Data | 1.00 | 0.93 | 0.78 | 0.27 |
| S5_E4_Data | 0.99 | 0.89 | 0.59 | 0.13 |
| S6_E4_Data | 0.95 | 0.80 | 0.89 | 0.20 |
| S7_E4_Data | 0.87 | 0.86 | 0.64 | 0.36 |
| S8_E4_Data | 1.00 | 0.92 | 0.91 | 0.12 |
| S9_E4_Data | 0.95 | 0.95 | 0.83 | 0.14 |

### EDA baseline: NeuroKit2 vs BioSPPy

| Subject | Mean SCL (µS) | SCR count | Mean SCR amplitude (µS) | Mean SCR rise time (s) |
|---|---|---|---|---|
| S10_E4_Data | 1.00 | 0.51 | 0.40 | 0.06 |
| S11_E4_Data | 1.00 | 0.39 | 0.43 | 0.08 |
| S13_E4_Data | 1.00 | 0.48 | 0.33 | 0.11 |
| S14_E4_Data | 0.90 | 0.33 | 0.54 | 0.03 |
| S15_E4_Data | 1.00 | 0.63 | 0.37 | 0.17 |
| S16_E4_Data | 1.00 | 0.72 | 0.75 | 0.05 |
| S17_E4_Data | 1.00 | 0.35 | 0.12 | 0.00 |
| S2_E4_Data | 1.00 | 0.36 | 0.08 | 0.12 |
| S3_E4_Data | 1.00 | 0.61 | 0.44 | 0.37 |
| S4_E4_Data | 1.00 | 0.75 | 0.57 | -0.05 |
| S5_E4_Data | 1.00 | 0.49 | 0.27 | -0.04 |
| S6_E4_Data | 1.00 | 0.37 | 0.59 | 0.11 |
| S7_E4_Data | 1.00 | 0.33 | 0.24 | 0.10 |
| S8_E4_Data | 1.00 | 0.71 | 0.74 | 0.03 |
| S9_E4_Data | 1.00 | 0.18 | 0.39 | 0.08 |

### EDA sampling rate: Affective Lab at 2 Hz vs original rate

| Subject | Mean SCL (µS) | SCR count | Mean SCR amplitude (µS) | Mean SCR rise time (s) |
|---|---|---|---|---|
| S10_E4_Data | 1.00 | 0.95 | 0.56 | 0.48 |
| S11_E4_Data | 0.99 | 0.81 | 0.92 | 0.27 |
| S13_E4_Data | 0.94 | 0.66 | 0.87 | 0.39 |
| S14_E4_Data | 0.96 | 0.90 | 0.91 | 0.44 |
| S15_E4_Data | 1.00 | 0.92 | 0.88 | 0.18 |
| S16_E4_Data | 1.00 | 0.95 | 0.83 | 0.45 |
| S17_E4_Data | 0.99 | 0.85 | 0.86 | 0.26 |
| S2_E4_Data | 0.97 | 0.88 | 0.91 | 0.42 |
| S3_E4_Data | 1.00 | 0.90 | 0.98 | 0.45 |
| S4_E4_Data | 1.00 | 0.96 | 0.95 | 0.42 |
| S5_E4_Data | 1.00 | 0.88 | 0.93 | 0.34 |
| S6_E4_Data | 0.94 | 0.75 | 0.92 | 0.47 |
| S7_E4_Data | 0.96 | 0.72 | 0.92 | 0.43 |
| S8_E4_Data | 1.00 | 0.93 | 0.98 | 0.15 |
| S9_E4_Data | 0.98 | 0.96 | 0.90 | 0.29 |

### EDA sampling rate: Affective Lab at 1 Hz vs original rate

| Subject | Mean SCL (µS) | SCR count | Mean SCR amplitude (µS) | Mean SCR rise time (s) |
|---|---|---|---|---|
| S10_E4_Data | 0.99 | 0.78 | 0.69 | 0.11 |
| S11_E4_Data | 0.93 | 0.49 | 0.88 | 0.06 |
| S13_E4_Data | 0.70 | 0.32 | 0.82 | 0.14 |
| S14_E4_Data | 0.85 | 0.80 | 0.60 | 0.09 |
| S15_E4_Data | 1.00 | 0.72 | 0.74 | 0.01 |
| S16_E4_Data | 0.99 | 0.79 | 0.72 | 0.04 |
| S17_E4_Data | 0.88 | 0.54 | 0.79 | 0.03 |
| S2_E4_Data | 0.94 | 0.62 | 0.70 | 0.09 |
| S3_E4_Data | 0.94 | 0.62 | 0.91 | 0.12 |
| S4_E4_Data | 0.96 | 0.89 | 0.97 | 0.17 |
| S5_E4_Data | 0.95 | 0.66 | 0.71 | 0.11 |
| S6_E4_Data | 0.73 | 0.49 | 0.89 | 0.12 |
| S7_E4_Data | 0.91 | 0.38 | 0.80 | 0.16 |
| S8_E4_Data | 1.00 | 0.79 | 0.96 | 0.03 |
| S9_E4_Data | 0.96 | 0.78 | 0.65 | 0.04 |

### HRV: Affective Lab vs hrv-analysis (same beat intervals)

| Subject | SDNN (ms) | RMSSD (ms) | pNN50 (%) | LF power (ms²) | HF power (ms²) | LF/HF | SD1 (ms) | SD2 (ms) | Sample entropy |
|---|---|---|---|---|---|---|---|---|---|
| S10_E4_Data | 1.00 | 1.00 | 1.00 | 0.74 | 0.88 | 0.25 | 1.00 | 1.00 | 1.00 |
| S11_E4_Data | 1.00 | 1.00 | 1.00 | 0.65 | 0.71 | 0.65 | 1.00 | 1.00 | 0.95 |
| S13_E4_Data | 1.00 | 1.00 | 1.00 | 0.87 | 0.70 | 0.87 | 1.00 | 1.00 | 1.00 |
| S14_E4_Data | 1.00 | 1.00 | 1.00 | 0.60 | 0.71 | 0.40 | 1.00 | 1.00 | 1.00 |
| S15_E4_Data | 1.00 | 1.00 | 1.00 | 0.71 | 0.72 | 0.55 | 1.00 | 1.00 | 0.53 |
| S16_E4_Data | 1.00 | 1.00 | 1.00 | 0.34 | 0.58 | 0.25 | 1.00 | 1.00 | 0.99 |
| S2_E4_Data | 1.00 | 1.00 | 1.00 | 0.79 | 0.81 | 0.27 | 1.00 | 1.00 | 1.00 |
| S4_E4_Data | 1.00 | 1.00 | 1.00 | 0.62 | 0.61 | 0.63 | 1.00 | 1.00 | 0.97 |
| S6_E4_Data | 1.00 | 1.00 | 1.00 | 0.56 | 0.44 | 0.40 | 1.00 | 1.00 | 1.00 |
| S7_E4_Data | 1.00 | 1.00 | 1.00 | 0.53 | 0.92 | 0.32 | 1.00 | 1.00 | 0.89 |
| S8_E4_Data | 1.00 | 1.00 | 1.00 | 0.62 | 0.92 | 0.33 | 1.00 | 1.00 | – |
| S9_E4_Data | 1.00 | 1.00 | 1.00 | 0.67 | 0.78 | 0.16 | 1.00 | 1.00 | 0.75 |

### HRV gaps: Affective Lab adjacent beats only vs joined across gaps

| Subject | RMSSD (ms) | pNN50 (%) | SD1 (ms) |
|---|---|---|---|
| S10_E4_Data | 0.98 | 1.00 | 0.98 |
| S11_E4_Data | 0.96 | 0.99 | 0.96 |
| S13_E4_Data | 0.99 | 0.99 | 0.99 |
| S14_E4_Data | 1.00 | 1.00 | 1.00 |
| S15_E4_Data | 1.00 | 1.00 | 1.00 |
| S16_E4_Data | 1.00 | 0.99 | 1.00 |
| S2_E4_Data | 0.97 | 1.00 | 0.97 |
| S4_E4_Data | 1.00 | 1.00 | 1.00 |
| S6_E4_Data | 0.96 | 0.99 | 0.96 |
| S7_E4_Data | 0.97 | 1.00 | 0.97 |
| S8_E4_Data | 0.94 | 0.99 | 0.94 |
| S9_E4_Data | 0.99 | 0.99 | 0.99 |

### HRV approximation: from averaged heart rate vs from measured beat intervals

| Subject | SDNN (ms) | RMSSD (ms) | pNN50 (%) | LF/HF |
|---|---|---|---|---|
| S10_E4_Data | -0.02 | 0.00 | 0.00 | -0.00 |
| S11_E4_Data | 0.07 | 0.00 | 0.00 | -0.00 |
| S13_E4_Data | 0.10 | 0.00 | 0.00 | 0.00 |
| S14_E4_Data | -0.10 | -0.00 | 0.00 | -0.00 |
| S15_E4_Data | 0.01 | -0.00 | 0.00 | -0.00 |
| S16_E4_Data | -0.06 | 0.00 | 0.00 | 0.00 |
| S2_E4_Data | 0.07 | 0.00 | 0.00 | 0.00 |
| S4_E4_Data | 0.07 | 0.00 | 0.00 | 0.00 |
| S6_E4_Data | -0.03 | 0.00 | 0.00 | 0.00 |
| S7_E4_Data | -0.00 | -0.00 | 0.00 | 0.00 |
| S8_E4_Data | -0.04 | -0.00 | 0.00 | 0.00 |
| S9_E4_Data | -0.05 | 0.00 | 0.00 | 0.00 |
