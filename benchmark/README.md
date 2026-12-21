# Benchmarks

Two scripts measure how far Affective Lab's outputs can be trusted. Both call the same code the web app runs (`python/analyze.py` and `lib/columnMapping.js`), so the results describe the shipped pipeline.

## Setup

Install the main project's Python packages first (see the top-level README), then the reference tools:

```bash
pip install -r benchmark/requirements.txt
```

## 1. Signal benchmark: `benchmark.py`

It compares Affective Lab with independent tools, window by window, on the same recordings:

| Comparison | Reference | Window | Metrics |
|---|---|---|---|
| EDA | NeuroKit2 default pipeline, BioSPPy | 60 s | mean SCL, SCR count, mean SCR amplitude, mean SCR rise time |
| EDA baseline | NeuroKit2 vs BioSPPy | 60 s | same; shows how much the reference tools agree with each other |
| EDA sampling rate | Affective Lab at the original rate | 60 s | same, after decimating to 2 Hz and 1 Hz |
| HRV | hrv-analysis, on identical cleaned beat intervals | 300 s | SDNN, RMSSD, pNN50, LF, HF, LF/HF, SD1, SD2, sample entropy |
| HRV approximation | HRV from measured beat intervals | 300 s | SDNN, RMSSD, pNN50, LF/HF estimated from averaged heart rate |

For each metric it reports the number of windows, Spearman's ρ, Lin's concordance correlation coefficient (CCC), mean absolute error (also as % of the reference mean), and the Bland–Altman bias with 95 % limits of agreement.

### Data

It reads Empatica E4 exports, the format WESAD uses. It searches the given folder recursively for `EDA.csv`, and uses `IBI.csv` and `HR.csv` from the same folder when present. To run it on WESAD, download the dataset and point `--data` at its root folder:

```bash
python benchmark/benchmark.py --data /path/to/WESAD --plots
```

Options:

- `--data DIR`: a folder of E4 exports; repeat it for several datasets.
- `--eda-window` and `--hrv-window`: window lengths in seconds (defaults 60 and 300).
- `--min-coverage`: the share of an HRV window that clean beats must cover (default 0.8). E4 beat files have gaps, so windows with too many missing beats are skipped.
- `--plots`: also write Bland–Altman plots.
- `--out DIR`: where to write results (default `benchmark/results/<timestamp>/`).

`--synthetic N` runs on N simulated subjects instead, to check that the script works. **Do not report synthetic results as validation**; the summary marks them as synthetic.

### Output

- `summary.md`: all tables, plus the data description, settings and software versions (including the Affective Lab commit).
- `agreement_tables.tex`: the same tables in booktabs format, ready for a LaTeX paper.
- `agreement.csv`: one row per comparison and metric.
- `windows_*.csv`: the per-window values behind every statistic.
- `bland_altman_*.png`: Bland–Altman plots (with `--plots`).
- `per_subject.md` and `agreement_by_subject.csv` (when there is more than one subject): the same statistics computed within each subject, summarised as median [IQR] across subjects, plus a CCC table per subject. Pooled statistics mix differences between people with differences within a person, which can make agreement look better; report the per-subject figures alongside them. To redo this step for an earlier run: `python benchmark/per_subject.py benchmark/results/<run>`.

`gap_effect.py` measures how gap handling changes RMSSD, pNN50 and SD1 over whole E4 recordings, where gaps are common: adjacent beats only (what the app reports) against intervals joined across gaps. Run `python benchmark/gap_effect.py --data <folder>`; results go to `benchmark/results/wesad_all_e4_gaps/`.

### WESAD results (wrist E4, 15 subjects)

`benchmark/results/` holds the runs on the WESAD E4 wrist data of all 15 subjects (S2–S17; WESAD has no S1 or S12):

- `wesad_all_e4_hrv300/`: 300 s HRV windows. Only 16 windows across all subjects have enough clean beats, because E4 beat files have long gaps.
- `wesad_all_e4_hrv60/`: 60 s HRV windows (161 windows). Use it for time-domain and Poincaré HRV; LF and LF/HF are not reliable on 60 s.
- `wesad_S2_e4_hrv300/`, `wesad_S2_e4_hrv60/`: the single-subject runs on S2.

The EDA results are identical in both all-subject folders (1774 windows of 60 s).

### Fairness choices

- Every tool uses the same minimum SCR amplitude (0.01 µS).
- BioSPPy's EDA function applies a fixed 5 Hz low-pass filter, which cannot run below 10 Hz. Its input is therefore resampled to 16 Hz by linear interpolation, which adds no information.
- Both HRV tools receive the same beat intervals, cleaned once with the app's filter. So differences come from the HRV computation, not from artefact handling.
- Windows are cut after each tool processes the whole recording, as a user would run it.

## 2. Column-mapping benchmark: `mapping_benchmark.js`

It scores the column-type detection against labelled headers:

```bash
node benchmark/mapping_benchmark.js
```

- It always scores the offline name rules.
- It also scores the LLM detector when an API key is set (`OPENROUTER_API_KEY` or `ANTHROPIC_API_KEY`, in the environment or `.env`). That sends each case's headers and 5 sample rows to the provider, as the server does. Use `--provider openrouter|anthropic` to choose the provider, `--model id1,id2,...` to compare several models in one run, `--repeats N` to measure how consistent each model is across runs, and `--no-llm` to skip it.

```bash
node benchmark/mapping_benchmark.js --provider openrouter --repeats 3 \
  --model anthropic/claude-sonnet-5.5,openai/gpt-5.4-mini,meta-llama/llama-3.3-70b-instruct
```
- `mapping_cases.json` holds 22 hand-made cases (91 columns) styled after common devices and datasets. They include units in names, long device-style names, German and Spanish names, bare axis names, EEG electrode names and columns that should be ignored. The sample values are synthetic.
- To score real files, put them in a folder with a `truth.json` that maps each file name to `{ "column": "type" }`, then run with `--csv-dir that_folder`. Columns missing from `truth.json` count as `unknown`.

Errors are split into three kinds:

- **missed:** a signal marked as unknown. The user has to fix it, but nothing wrong is analysed.
- **wrong signal type:** a column analysed as the wrong signal. This is the dangerous case.
- **non-signal analysed:** for example an ID column treated as a signal.

Output goes to `benchmark/results/mapping_<timestamp>/`: `mapping_summary.md`, `mapping_predictions.csv` and `mapping_metrics.json`.

Do not tune the name rules on `mapping_cases.json` and then report the score; that would overstate their accuracy. Add new cases first, or evaluate on real files.
