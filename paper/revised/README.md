# Revised paper

`main.tex` and `references.bib` are the ACII submission (`main_4.tex`, `references_2.bib`) updated to match the current code and the WESAD benchmark.

## Build

Put your existing figures in `figures/` (`affective lab.png`, `hr.png`, `scr.png`), then:

```bash
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

`main_preview.pdf` was built with grey placeholders for those three screenshots.

`figures/bland_altman_eda.pdf` is generated from the benchmark results:

```bash
python paper/revised/make_figures.py
```

## What changed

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

1. **Recapture `hr.png` and `scr.png`.** The old screenshots show SCR results and clinical wording ("healthy autonomic balance") that the current version no longer produces. The new captions describe what it does produce.
2. **Name the 10-day dataset** in Section VII-A, with its licence or data-use agreement (marked `TODO` in the source).
3. **LLM column-mapping score:** run `node benchmark/mapping_benchmark.js --repeats 3` with `ANTHROPIC_API_KEY` set, and replace the red placeholder in Section VII-D.
4. **Check the page limit** of the target venue. This version is about 8.3 pages plus 2.5 pages of references; the ACII version was 8 pages in total.
