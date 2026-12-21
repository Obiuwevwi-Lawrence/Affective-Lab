# Column-mapping benchmark

Generated 2026-12-21 01:24. 22 files, 91 columns (hand-made cases, synthetic values).

| Method | Column accuracy | Files fully correct | Missed (marked unknown) | Wrong signal type | Non-signal analysed |
|---|---|---|---|---|---|
| Name rules (offline) | 74.7% (68/91) | 13/22 | 23 | 0 | 0 |
| anthropic/claude-sonnet-5.5 (OpenRouter), run 1 of 3 | 96.7% (88/91) | 20/22 | 1 | 0 | 2 |
| openai/gpt-5.4-mini (OpenRouter), run 1 of 3 | 97.8% (89/91) | 20/22 | 1 | 0 | 1 |
| google/gemini-3.5-flash (OpenRouter), run 1 of 3 | 98.9% (90/91) | 21/22 | 1 | 0 | 0 |
| meta-llama/llama-3.3-70b-instruct (OpenRouter), run 1 of 3 | 96.7% (88/91) | 19/22 | 1 | 0 | 2 |
| qwen/qwen3.5-9b (OpenRouter), run 1 of 3 | 96.7% (88/91) | 20/22 | 1 | 0 | 2 |
| mistralai/ministral-8b-2512 (OpenRouter), run 1 of 3 | 90.1% (82/91) | 14/22 | 6 | 0 | 3 |

## Language models over all runs

| Model | Mean column accuracy [min, max] | Mean files fully correct | Mean missed | Mean wrong signal type | Mean non-signal analysed | Same answer in every run | Failed calls (name rules used) |
|---|---|---|---|---|---|---|---|
| anthropic/claude-sonnet-5.5 | 97.4% [96.7%, 97.8%] | 20.0/22 | 1.0 | 0.0 | 1.3 | 98.9% | 0 |
| openai/gpt-5.4-mini | 97.4% [96.7%, 97.8%] | 19.7/22 | 1.0 | 0.0 | 1.3 | 98.9% | 0 |
| google/gemini-3.5-flash | 98.9% [98.9%, 98.9%] | 21.0/22 | 1.0 | 0.0 | 0.0 | 100.0% | 0 |
| meta-llama/llama-3.3-70b-instruct | 96.7% [96.7%, 96.7%] | 19.0/22 | 1.0 | 0.0 | 2.0 | 98.9% | 1 |
| qwen/qwen3.5-9b | 94.5% [92.3%, 96.7%] | 19.0/22 | 2.3 | 0.0 | 2.7 | 93.4% | 3 |
| mistralai/ministral-8b-2512 | 90.1% [90.1%, 90.1%] | 14.0/22 | 6.0 | 0.0 | 3.0 | 100.0% | 0 |

## Name rules (offline)

| Type | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| time | 22 | 100.0% | 72.7% | 84.2% |
| eda | 16 | 100.0% | 81.3% | 89.7% |
| hr | 12 | 100.0% | 75.0% | 85.7% |
| ibi | 5 | 100.0% | 100.0% | 100.0% |
| spo2 | 3 | 100.0% | 100.0% | 100.0% |
| emg | 3 | 100.0% | 66.7% | 80.0% |
| eeg | 3 | – | 0.0% | 0.0% |
| temp | 4 | 100.0% | 100.0% | 100.0% |
| resp | 2 | 100.0% | 50.0% | 66.7% |
| accel | 7 | 100.0% | 57.1% | 72.7% |
| label | 6 | 100.0% | 50.0% | 66.7% |
| unknown | 8 | 25.8% | 100.0% | 41.0% |

### Failures

| Case | Column | Correct | Predicted | Kind |
|---|---|---|---|---|
| bare_axes | `t` | time | unknown | missed |
| bare_axes | `x` | accel | unknown | missed |
| bare_axes | `y` | accel | unknown | missed |
| bare_axes | `z` | accel | unknown | missed |
| rr_short | `sample` | time | unknown | missed |
| german | `Zeit` | time | unknown | missed |
| german | `Hautleitwert` | eda | unknown | missed |
| german | `Herzfrequenz` | hr | unknown | missed |
| spanish | `tiempo` | time | unknown | missed |
| spanish | `conductancia_piel` | eda | unknown | missed |
| spanish | `frecuencia_cardiaca` | hr | unknown | missed |
| lab_biopac_style | `min` | time | unknown | missed |
| lab_biopac_style | `CH1 EDA100C` | eda | unknown | missed |
| lab_biopac_style | `CH3 RSP100C` | resp | unknown | missed |
| lab_biopac_style | `CH4 EMG100C` | emg | unknown | missed |
| eeg_channels | `Fp1` | eeg | unknown | missed |
| eeg_channels | `Fp2` | eeg | unknown | missed |
| eeg_channels | `Cz` | eeg | unknown | missed |
| ids_and_index | `session` | label | unknown | missed |
| self_report | `valence_rating` | label | unknown | missed |
| self_report | `arousal_rating` | label | unknown | missed |
| ambiguous_sc | `t_s` | time | unknown | missed |
| ambiguous_sc | `HRbpm` | hr | unknown | missed |

## anthropic/claude-sonnet-5.5 (OpenRouter), run 1 of 3

Agreement between repeated runs: 98.9% of columns got the same type every time.

| Type | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| time | 22 | 95.7% | 100.0% | 97.8% |
| eda | 16 | 100.0% | 100.0% | 100.0% |
| hr | 12 | 100.0% | 100.0% | 100.0% |
| ibi | 5 | 100.0% | 100.0% | 100.0% |
| spo2 | 3 | 100.0% | 100.0% | 100.0% |
| emg | 3 | 100.0% | 100.0% | 100.0% |
| eeg | 3 | 100.0% | 100.0% | 100.0% |
| temp | 4 | 100.0% | 100.0% | 100.0% |
| resp | 2 | 100.0% | 100.0% | 100.0% |
| accel | 7 | 87.5% | 100.0% | 93.3% |
| label | 6 | 100.0% | 83.3% | 90.9% |
| unknown | 8 | 85.7% | 75.0% | 80.0% |

### Failures

| Case | Column | Correct | Predicted | Kind |
|---|---|---|---|---|
| ids_and_index | `Unnamed: 0` | unknown | time | non-signal analysed |
| ids_and_index | `session` | label | unknown | missed |
| fitness_tracker | `steps` | unknown | accel | non-signal analysed |

## openai/gpt-5.4-mini (OpenRouter), run 1 of 3

Agreement between repeated runs: 98.9% of columns got the same type every time.

| Type | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| time | 22 | 100.0% | 100.0% | 100.0% |
| eda | 16 | 100.0% | 100.0% | 100.0% |
| hr | 12 | 100.0% | 100.0% | 100.0% |
| ibi | 5 | 100.0% | 100.0% | 100.0% |
| spo2 | 3 | 100.0% | 100.0% | 100.0% |
| emg | 3 | 100.0% | 100.0% | 100.0% |
| eeg | 3 | 100.0% | 100.0% | 100.0% |
| temp | 4 | 100.0% | 100.0% | 100.0% |
| resp | 2 | 100.0% | 100.0% | 100.0% |
| accel | 7 | 87.5% | 100.0% | 93.3% |
| label | 6 | 100.0% | 83.3% | 90.9% |
| unknown | 8 | 87.5% | 87.5% | 87.5% |

### Failures

| Case | Column | Correct | Predicted | Kind |
|---|---|---|---|---|
| ids_and_index | `session` | label | unknown | missed |
| fitness_tracker | `steps` | unknown | accel | non-signal analysed |

## google/gemini-3.5-flash (OpenRouter), run 1 of 3

Agreement between repeated runs: 100.0% of columns got the same type every time.

| Type | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| time | 22 | 100.0% | 100.0% | 100.0% |
| eda | 16 | 100.0% | 100.0% | 100.0% |
| hr | 12 | 100.0% | 100.0% | 100.0% |
| ibi | 5 | 100.0% | 100.0% | 100.0% |
| spo2 | 3 | 100.0% | 100.0% | 100.0% |
| emg | 3 | 100.0% | 100.0% | 100.0% |
| eeg | 3 | 100.0% | 100.0% | 100.0% |
| temp | 4 | 100.0% | 100.0% | 100.0% |
| resp | 2 | 100.0% | 100.0% | 100.0% |
| accel | 7 | 100.0% | 100.0% | 100.0% |
| label | 6 | 100.0% | 83.3% | 90.9% |
| unknown | 8 | 88.9% | 100.0% | 94.1% |

### Failures

| Case | Column | Correct | Predicted | Kind |
|---|---|---|---|---|
| ids_and_index | `session` | label | unknown | missed |

## meta-llama/llama-3.3-70b-instruct (OpenRouter), run 1 of 3

Agreement between repeated runs: 98.9% of columns got the same type every time.

| Type | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| time | 22 | 100.0% | 100.0% | 100.0% |
| eda | 16 | 100.0% | 100.0% | 100.0% |
| hr | 12 | 92.3% | 100.0% | 96.0% |
| ibi | 5 | 100.0% | 100.0% | 100.0% |
| spo2 | 3 | 100.0% | 100.0% | 100.0% |
| emg | 3 | 100.0% | 100.0% | 100.0% |
| eeg | 3 | 100.0% | 100.0% | 100.0% |
| temp | 4 | 100.0% | 100.0% | 100.0% |
| resp | 2 | 100.0% | 100.0% | 100.0% |
| accel | 7 | 87.5% | 100.0% | 93.3% |
| label | 6 | 100.0% | 83.3% | 90.9% |
| unknown | 8 | 85.7% | 75.0% | 80.0% |

### Failures

| Case | Column | Correct | Predicted | Kind |
|---|---|---|---|---|
| lab_biopac_style | `CH2 ECG100C` | unknown | hr | non-signal analysed |
| ids_and_index | `session` | label | unknown | missed |
| fitness_tracker | `steps` | unknown | accel | non-signal analysed |

## qwen/qwen3.5-9b (OpenRouter), run 1 of 3

Agreement between repeated runs: 93.4% of columns got the same type every time.

| Type | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| time | 22 | 95.7% | 100.0% | 97.8% |
| eda | 16 | 100.0% | 100.0% | 100.0% |
| hr | 12 | 100.0% | 100.0% | 100.0% |
| ibi | 5 | 100.0% | 100.0% | 100.0% |
| spo2 | 3 | 100.0% | 100.0% | 100.0% |
| emg | 3 | 100.0% | 100.0% | 100.0% |
| eeg | 3 | 100.0% | 100.0% | 100.0% |
| temp | 4 | 100.0% | 100.0% | 100.0% |
| resp | 2 | 100.0% | 100.0% | 100.0% |
| accel | 7 | 87.5% | 100.0% | 93.3% |
| label | 6 | 100.0% | 83.3% | 90.9% |
| unknown | 8 | 85.7% | 75.0% | 80.0% |

### Failures

| Case | Column | Correct | Predicted | Kind |
|---|---|---|---|---|
| ids_and_index | `Unnamed: 0` | unknown | time | non-signal analysed |
| ids_and_index | `session` | label | unknown | missed |
| fitness_tracker | `steps` | unknown | accel | non-signal analysed |

## mistralai/ministral-8b-2512 (OpenRouter), run 1 of 3

Agreement between repeated runs: 100.0% of columns got the same type every time.

| Type | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| time | 22 | 94.7% | 81.8% | 87.8% |
| eda | 16 | 100.0% | 93.8% | 96.8% |
| hr | 12 | 100.0% | 100.0% | 100.0% |
| ibi | 5 | 83.3% | 100.0% | 90.9% |
| spo2 | 3 | 100.0% | 100.0% | 100.0% |
| emg | 3 | 100.0% | 100.0% | 100.0% |
| eeg | 3 | 100.0% | 100.0% | 100.0% |
| temp | 4 | 100.0% | 100.0% | 100.0% |
| resp | 2 | 100.0% | 100.0% | 100.0% |
| accel | 7 | 87.5% | 100.0% | 93.3% |
| label | 6 | 100.0% | 83.3% | 90.9% |
| unknown | 8 | 45.5% | 62.5% | 52.6% |

### Failures

| Case | Column | Correct | Predicted | Kind |
|---|---|---|---|---|
| generic_lowercase | `time` | time | unknown | missed |
| shimmer_style | `Shimmer_8665_GSR_Skin_Resistance_CAL` | eda | unknown | missed |
| lab_biopac_style | `CH2 ECG100C` | unknown | ibi | non-signal analysed |
| ids_and_index | `Unnamed: 0` | unknown | time | non-signal analysed |
| ids_and_index | `session` | label | unknown | missed |
| self_report | `time` | time | unknown | missed |
| fitness_tracker | `steps` | unknown | accel | non-signal analysed |
| oxygen_words | `time` | time | unknown | missed |
| ecg_and_rr | `time` | time | unknown | missed |
