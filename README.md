# Affective Lab

Affective Lab is a web app for analyzing physiological signals for affective computing. Upload a CSV of recordings such as electrodermal activity (EDA) and heart rate (HR), and it:

1. Uses Claude to work out what each column holds (EDA, HR, SpO₂, temperature, labels and so on).
2. Runs a Python pipeline (NeuroKit2, SciPy, scikit-learn) that extracts features and prepares plots.
3. Shows the results in the browser, with a chat assistant that answers questions about your data's metrics.

There is also a command-line batch runner for processing many CSV files at once.

## Features

- **EDA:** skin conductance level (SCL), skin conductance responses (SCR), amplitude, latency, rise and recovery time, non-specific SCRs, area under the curve, tonic/phasic decomposition, inter-peak intervals, time-windowed averages.
- **HR and HRV:**
  - time domain: SDNN, RMSSD, pNN50
  - frequency domain: LF, HF, LF/HF, power spectral density
  - nonlinear: Poincaré SD1/SD2, sample entropy, DFA
- **Other signals:** SpO₂, plus summary statistics for EMG, EEG, temperature, respiration and accelerometer columns.
- **Cross-signal views:** arousal timeline, stress heatmap, correlation scatter plots, PCA, valence–arousal circumplex and an emotion estimate.

## Project layout

```
server.js              Express server: upload, analysis and chat endpoints
public/index.html      Front end (single page)
python/analyze.py      Signal processing and feature extraction
python/run_analysis.py Batch runner for CSV files
sample_data.csv        Small example dataset (time, eda, hr, spo2)
WESAD/                 Example EDA and HR recordings in Empatica E4 format
paper/                 Paper draft (LaTeX), figures and exported reports
```

## Requirements

- Node.js 18 or later
- Python 3 with `pandas`, `numpy`, `scipy`, `scikit-learn` and `neurokit2`
- An Anthropic API key

## Setup

Install the Node dependencies:

```bash
npm install
```

Install the Python dependencies:

```bash
pip install pandas numpy scipy scikit-learn neurokit2
```

Create a `.env` file in the project root (it is git-ignored):

```
ANTHROPIC_API_KEY=your-key-here
PORT=3000
```

## Running the web app

```bash
npm start
```

Then open http://localhost:3000 and:

1. Upload a CSV file. The first row must be the column headers.
2. Check the detected column types.
3. Choose which analyses to run.
4. Explore the plots, and ask the chat assistant about the results.

You can try it with `sample_data.csv`. Uploaded files are saved to `uploads/`.

### API

| Endpoint        | Body                                   | Purpose                                                       |
|-----------------|----------------------------------------|---------------------------------------------------------------|
| `POST /upload`  | form field `csvfile`                   | Parse the CSV, detect column types, return a preview and `sessionId` |
| `POST /analyze` | `{ sessionId, selectedAnalyses }`      | Run `python/analyze.py` and return metrics and plot data      |
| `POST /chat`    | `{ sessionId, message }`               | Ask the assistant about the session's results                 |

Sessions are kept in memory, so they are lost when the server restarts.

## Batch analysis

`python/run_analysis.py` runs the pipeline on CSV files in `uploads/` and the project root, with no web server or API key needed. It maps columns from a list of known header names (`eda`, `gsr`, `basis_gsr`, `hr`, `basis_heart_rate`, `time`, `timestamp`, `spo2`, `temp`, `label`).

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

## License

MIT — see [LICENSE](LICENSE).
