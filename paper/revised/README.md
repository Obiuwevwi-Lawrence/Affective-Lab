# Revised paper

`main.tex` and `references.bib` are the ACII submission (`main_4.tex`, `references_2.bib`) updated to match the current code and the WESAD benchmark.

## Build

All figures are in `figures/`, so the paper builds as it is:

```bash
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

`main_preview.pdf` is the result.

The three app screenshots (`app_interface.png`, `app_hrv_ibi.png`, `app_eda_lowrate.png`) show the current version on WESAD subject S10. To recapture them, build the study files, start the app and run the capture script:

```bash
python3 study/prepare_study_files.py "<folder with S*_E4_Data>"
PORT=3055 HOST=127.0.0.1 node server.js
node paper/revised/capture_screenshots.js
```

`figures/bland_altman_eda.pdf` is generated from the benchmark results:

```bash
python paper/revised/make_figures.py
```

## What changed

### Sixth revision: AI-assistant figure

- **New Fig. 4** (`figures/app_assistant.png`): the assistant (Claude Sonnet 5.5 through OpenRouter) answering "Was this person stressed during the recording?" about the Fig. 1 recording. It quotes the computed metrics, flags the HRV estimated from averaged heart rate, and declines to say what the person felt. Every quoted number was checked against the computed metrics. The full exchange is in `figures/app_assistant.txt`.
- Recapture with `node paper/revised/capture_screenshots.js --assistant` while the app runs with an AI key. Replies come from the live model, so the wording changes from run to run.
- **App fix:** indented sub-lists in assistant replies now render as bullets.

### Fifth revision: language models for column mapping

- **Evaluation (Section VII-D):** the red placeholder is replaced by results for six models through OpenRouter (Claude Sonnet 5.5, GPT-5.4 mini, Gemini 3.5 Flash, Llama 3.3 70B, Qwen3.5 9B, Ministral 8B), three runs each, with a new Table VI. All beat the offline rules (90.1 % to 98.9 % of columns vs 74.7 %), and none assigned a signal to the wrong signal type. Results: `benchmark/results/mapping_openrouter_2026-12/`.
- **Architecture and privacy:** describe the in-app AI settings panel, OpenRouter and Anthropic as providers, and that OpenRouter passes the data on to the chosen model's host. The diagram node now says "LLM API".
- **Future work:** small open-weight models already do well, so a local model would let the AI features run offline.

### Fourth revision: abstract and figures

- **Abstract:** now states that beat-to-beat HRV uses adjacent beats only, and reports that joining across gaps would have inflated RMSSD by a median of 10 %. Trimmed elsewhere to keep its length.
- **Figures:** the three screenshots were grey placeholders. Fig. 1 is now the real interface; the old AI-assistant figure (Fig. 3) is replaced by the app's validity notes for beat intervals with gaps and for EDA at 0.5 Hz, because AI answers could not be captured without an API key.

### Third revision: gaps in beat data

- **Pipeline (HRV):** RMSSD, pNN50 and SD1 now use only differences between adjacent beats when the file has beat times.
- **Evaluation:** a new paragraph, "Gaps in beat data", reports the effect. On the benchmark windows it is small (RMSSD 2.7 % lower on 5 min windows). On whole E4 recordings, joining intervals across gaps raised RMSSD for every subject, by a median of 9.6 % and up to 20 % (`benchmark/gap_effect.py`, results in `benchmark/results/wesad_all_e4_gaps/`).
- **Limitations:** frequency-domain and nonlinear HRV are still computed on segments joined across gaps.
- **Conclusion:** one sentence on the gap result. The abstract is unchanged (249 words).

### Second revision: framing for users who do not program

- **Framing:** the paper is now aimed at people who cannot program and cannot pay for software (students, clinicians, new and occasional researchers). The benchmark is presented as the reason they can trust the results.
- **Abstract, introduction and conclusion:** rewritten around that goal. The abstract is 249 words.
- **Related work:** a new Table I compares tools on no-code use, cost, EDA, HRV and sampling-rate checks.
- **New subsection "Installation and Local Use":** describes the double-click launcher. The incorrect claim "no local Python or MATLAB setup" is gone.
- **Privacy:** written for local use (the app accepts connections from this computer only).
- **Discussion:** shorter, and centred on trust for users who cannot read code.
- **Limitations:** the two runtimes still have to be installed once, and the paper has no usability study yet.
- **Future work:** a usability study with non-programmers comes first, then a packaged installer.

### First revision

- **Abstract and introduction:** now report the WESAD agreement results and list three contributions (platform, agreement evaluation, released benchmark). The abstract is 248 words.
- **Architecture:** offline name rules as the default mapper; the LLM is optional. Twelve column types including IBI/RR. The diagram labels are updated.
- **Pipeline (Section IV):** rewritten to match the code. cvxEDA instead of CDA; low-pass only, with no detrending; the sampling-rate table (Table I); fixed 0.01 µS SCR threshold; trough-based rise time; no latency without stimulus markers; HRV from measured IBI, with HR-derived HRV labelled as a proxy.
- **New Section VI, Privacy, Ethics, and Responsible Use:** what is sent to the LLM, offline mode, session deletion, no clinical claims.
- **Section VII, Evaluation:** replaces "Feasibility Demonstration" and removes the duplicated "Scope" subsection.
  - The 10-day recording rerun with the current code.
  - WESAD agreement: Tables II–IV and the Bland–Altman figure.
  - Column-mapping results.
- **Discussion:** no longer ACII-specific; new limitations (one device, agreement is not accuracy, no Ledalab/Kubios, no usability study); usability study first in future work.
- **Fixes:** two undefined figure references (`fig:results`, `fig:chat`) were removed.
- **Bibliography:** three new entries (Lin 1989 CCC, Bland–Altman 1986, hrv-analysis).

## Still to do

1. **Name the 10-day dataset** in Section VII-A, with its licence or data-use agreement (marked `TODO` in the source).
2. **Test the Windows and macOS launchers** on clean machines before submission; only the Linux launcher has been tested so far (marked `TODO` in the Limitations).
3. **Check the page limit** of the target venue. This version is 12 pages including about 2.5 pages of references; the ACII version was 8 pages in total.
