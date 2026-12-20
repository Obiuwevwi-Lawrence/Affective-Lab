# Affective Lab

Affective Lab is a web app for analyzing physiological signals for affective computing. Upload a CSV of recordings such as electrodermal activity (EDA) and heart rate (HR), and it:

1. Suggests what each column holds (EDA, heart rate, beat intervals, SpO₂, temperature, labels and so on), using Claude or, in offline mode, column-name rules. You can correct every suggestion before running.
2. Runs a Python pipeline (NeuroKit2, SciPy, scikit-learn) that extracts features and prepares plots, adapting to the recording's sampling rate.
3. Shows the results in the browser, with notes on what the recording can and cannot support, and an optional chat assistant that answers questions about the computed metrics.

There is also a command-line batch runner for processing many CSV files at once.

## Features

- **EDA:** tonic/phasic decomposition with cvxEDA (Greco et al., 2016), skin conductance level (SCL), skin conductance responses (SCRs, minimum amplitude 0.01 µS), SCR amplitude, rise and recovery time (measured from the nearest preceding trough of the phasic signal; a rise with no trough within 5 s is left out rather than stretched), inter-peak intervals, area under the curve, time-windowed averages.
- **HRV**, computed with NeuroKit2 from measured beat intervals (an IBI/RR column):
  - time domain: SDNN, RMSSD, pNN50
  - frequency domain: LF, HF (ms²), LF/HF, power spectral density
  - nonlinear: Poincaré SD1/SD2, sample entropy, DFA α1
- **Heart rate:** summary statistics. If you only have heart rate in BPM, HRV is estimated from 60000/HR and clearly labelled as an approximation.
- **Other signals:** SpO₂, plus summary statistics for EMG, EEG, temperature, respiration and accelerometer columns.
- **Cross-signal views:** arousal timeline, stress heatmap, correlation scatter plots and PCA.
- **Exploratory proxies:** a valence–arousal circumplex and stress index built from simple rules. They are labelled in the app as exploratory and are not validated emotion or stress measures.

### What each sampling rate supports

| Signal | Sampling rate | What is computed |
|---|---|---|
| EDA | 4 Hz or more | Full tonic/phasic decomposition and SCR timing |
| EDA | 1–4 Hz | Decomposition and SCR counts; rise and recovery times flagged as imprecise |
| EDA | below 1 Hz | Tonic level only; no SCR metrics, because SCRs last only a few seconds |
| Heart rate (BPM) | 1 Hz or more | Approximate HRV from 60000/HR, labelled as approximate |
| Heart rate (BPM) | below 1 Hz | Heart rate summaries and its long-term standard deviation only |
| Beat intervals (IBI/RR) | any | Standard HRV, after removing out-of-range and ectopic intervals |

SCR latency is not reported: it is measured from a stimulus, and uploaded files have no stimulus markers. If the tonic estimate goes negative, usually because of motion artefacts, the app shows a data-quality warning.

## Project layout

```
server.js              Express server: upload, analysis and chat endpoints
public/index.html      Front end (single page)
python/analyze.py      Signal processing and feature extraction
python/run_analysis.py Batch runner for CSV files
lib/columnMapping.js   Column-type detection (name rules and Claude)
benchmark/             Agreement and column-mapping benchmarks
sample_data.csv        Small example dataset (time, eda, hr, spo2)
WESAD/                 Example EDA and HR recordings in Empatica E4 format
paper/                 Paper draft (LaTeX), figures and exported reports
```

## Requirements

- Node.js 18 or later
- Python 3 with `pandas`, `numpy`, `scipy`, `scikit-learn`, `neurokit2` and `cvxopt` (needed for cvxEDA)
- Optionally, an Anthropic API key for LLM column suggestions and the chat assistant

## Setup

Install the Node dependencies:

```bash
npm install
```

Install the Python dependencies:

```bash
pip install pandas numpy scipy scikit-learn neurokit2 cvxopt
```

Create a `.env` file in the project root (it is git-ignored):

```
ANTHROPIC_API_KEY=your-key-here
PORT=3000
```

### Privacy and offline mode

With an API key, the column names and first 5 rows of each upload are sent to Anthropic's API to suggest column types. Chat questions are sent too, together with the computed metrics. Raw signals are never sent.

To keep all data on your server, leave out the API key or set `LLM_DISABLED=1`. Column types are then suggested from column-name rules, and the chat assistant is turned off. Use this mode for sensitive or clinical data.

Uploaded files are deleted when a session has been idle for 6 hours.

## Running the web app

```bash
npm start
```

Then open http://localhost:3000 and:

1. Upload a CSV file. The first row must be the column headers.
2. Check the suggested column types, and correct any that are wrong using the drop-downs.
3. Choose which analyses to run.
4. Read the notes above the metrics, which say what the recording can support. Then explore the plots, and ask the chat assistant about the results.

You can try it with `sample_data.csv`. Uploaded files are saved to `uploads/`.

### API

| Endpoint        | Body                                   | Purpose                                                       |
|-----------------|----------------------------------------|---------------------------------------------------------------|
| `POST /upload`  | form field `csvfile`                   | Parse the CSV, detect column types, return a preview and `sessionId` |
| `POST /analyze` | `{ sessionId, selectedAnalyses, columnMap? }` | Apply any corrected column types, run `python/analyze.py` and return metrics and plot data |
| `POST /chat`    | `{ sessionId, message }`               | Ask the assistant about the session's results                 |

Sessions are kept in memory, so they are lost when the server restarts.

## Batch analysis

`python/run_analysis.py` runs the pipeline on CSV files in `uploads/` and the project root, with no web server or API key needed. It maps columns from a list of known header names (`eda`, `gsr`, `basis_gsr`, `hr`, `basis_heart_rate`, `ibi`, `rr`, `rri`, `time`, `timestamp`, `spo2`, `temp`, `label`).

Pick files interactively:

```bash
python python/run_analysis.py
```

Run one file:

```bash
python python/run_analysis.py --file sample_data.csv
```

Run every file and write a combined summary:

```bash
python python/run_analysis.py --all --summary
```

Each run writes `metrics.json`, `metrics.csv` and `summary.txt` to `results/<run_id>/`. With `--summary`, it also writes `results/batch_summary.csv`.

## Benchmarks

`benchmark/` holds two scripts that measure how far the outputs can be trusted. They compare the EDA and HRV results with NeuroKit2, BioSPPy and hrv-analysis, and score the column-type detection. See [benchmark/README.md](benchmark/README.md).

## License

MIT — see [LICENSE](LICENSE).
