"""
run_analysis.py — Affective Lab batch runner
=============================================
Scans for CSV files, runs analyze.py on each, saves results to
results/<run_id>/

Usage
-----
  # Interactive: pick from a list
  python run_analysis.py

  # Run a specific file directly
  python run_analysis.py --file ../uploads/some-file.csv

  # Run ALL uploads automatically (no prompt)
  python run_analysis.py --all

  # Run all and save a combined summary
  python run_analysis.py --all --summary

Output
------
  results/<run_id>/metrics.json     — all extracted EDA + HRV numbers
  results/<run_id>/metrics.csv      — same thing, spreadsheet-friendly
  results/<run_id>/summary.txt      — human-readable report
  results/batch_summary.csv         — combined table across all runs (--summary)
"""

import os
import sys
import json
import subprocess
import argparse
import re
import csv
from datetime import datetime
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────────────
SCRIPT_DIR   = Path(__file__).parent
EMOTION_ROOT = SCRIPT_DIR.parent
UPLOADS_DIR  = EMOTION_ROOT / "uploads"
RESULTS_DIR  = EMOTION_ROOT / "results"
ANALYZE_PY   = SCRIPT_DIR / "analyze.py"
RESULTS_DIR.mkdir(exist_ok=True)

# Column map: what to tell analyze.py about this dataset's columns
# Auto-detected for known schemas; falls back to asking user
KNOWN_SCHEMAS = {
    # ws-testing / ws-training datasets (your Empatica-style data)
    "basis_gsr":        "eda",
    "basis_heart_rate": "hr",
    "timestamp":        "time",
    "label":            "label",
    "glucose_level":    "unknown",
    # generic
    "eda":  "eda",
    "gsr":  "eda",
    "hr":   "hr",
    "time": "time",
    "spo2": "spo2",
    "temp": "temp",
    "ibi":  "ibi",
    "rr":   "ibi",
    "rri":  "ibi",
}


# ── Helpers ──────────────────────────────────────────────────────────────────

def detect_column_map(csv_path):
    """Auto-map CSV columns using KNOWN_SCHEMAS."""
    with open(csv_path, newline="") as f:
        headers = next(csv.reader(f))
    col_map = {}
    for h in headers:
        key = h.strip().lower()
        if key in KNOWN_SCHEMAS:
            signal_type = KNOWN_SCHEMAS[key]
            if signal_type != "unknown" and signal_type not in col_map.values():
                col_map[h] = signal_type
            elif signal_type == "unknown":
                col_map[h] = "unknown"
    return col_map, headers


def run_analyze(csv_path, col_map):
    """Invoke analyze.py via subprocess, return parsed JSON result.

    analyze.py interface:
        argv[1] = filepath
        argv[2] = session_id
        argv[3] = column_map JSON  (claude_map format)
        argv[4] = selected analyses JSON (optional)
    """
    import uuid
    session_id   = str(uuid.uuid4())
    col_map_json = json.dumps(col_map)
    selected_json = json.dumps(["eda", "hr", "spo2", "emotion", "pca"])

    try:
        result = subprocess.run(
            [sys.executable, str(ANALYZE_PY),
             str(csv_path), session_id, col_map_json, selected_json],
            capture_output=True,
            text=True,
            timeout=120
        )
        if result.returncode != 0:
            return None, result.stderr.strip()
        # analyze.py may print debug lines to stderr; stdout is the JSON
        stdout = result.stdout.strip()
        if not stdout:
            return None, f"No output.\nSTDERR: {result.stderr[:500]}"
        return json.loads(stdout), None
    except subprocess.TimeoutExpired:
        return None, "Timeout (>120s)"
    except json.JSONDecodeError as e:
        return None, f"JSON parse error: {e}\nRaw: {result.stdout[:500]}"
    except Exception as e:
        return None, str(e)


def extract_flat_metrics(data):
    """Flatten JSON result to a dict of scalar metrics."""
    flat = {}

    def walk(obj, prefix=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                walk(v, f"{prefix}{k}.")
        elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
            flat[prefix.rstrip(".")] = round(float(obj), 6)
        elif isinstance(obj, str):
            flat[prefix.rstrip(".")] = obj

    # analyze.py stores metrics under data['metrics']
    metrics = data.get("metrics", data)  # fallback to root if flat
    for section in ["eda", "hr", "spo2", "emotion"]:
        if section in metrics and isinstance(metrics[section], dict):
            walk(metrics[section], f"{section}.")

    return flat


def save_results(run_id, csv_path, data, col_map):
    """Save metrics.json, metrics.csv, and summary.txt."""
    out_dir = RESULTS_DIR / run_id
    out_dir.mkdir(exist_ok=True)

    # metrics.json
    metrics_json = {
        "source_file": str(csv_path),
        "run_id":      run_id,
        "timestamp":   datetime.now().isoformat(),
        "column_map":  col_map,
        "metrics":     {k: v for k, v in data.items()
                        if k not in ("plots",)},
    }
    with open(out_dir / "metrics.json", "w") as f:
        json.dump(metrics_json, f, indent=2, default=str)

    # metrics.csv
    flat = extract_flat_metrics(data)
    with open(out_dir / "metrics.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["metric", "value"])
        for k, v in flat.items():
            w.writerow([k, v])

    # summary.txt
    lines = []
    lines.append("=" * 60)
    lines.append(f"AFFECTIVE LAB — Analysis Summary")
    lines.append(f"File:      {Path(csv_path).name}")
    lines.append(f"Run ID:    {run_id}")
    lines.append(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 60)

    # analyze.py stores everything under data['metrics']
    m    = data.get("metrics", {})
    eda  = m.get("eda", {})
    hrv  = m.get("hr", {})
    spo2 = m.get("spo2", {})
    emotion = m.get("emotion", {})

    if eda:
        lines.append("\n── EDA / Skin Conductance ──────────────────────────")
        lines.append(f"  Validity:        {eda.get('eda_validity', 'N/A')} ({eda.get('eda_decomposition_method', 'N/A')})")
        if eda.get('eda_validity_note'):
            lines.append(f"  Note:            {eda['eda_validity_note']}")
        lines.append(f"  SCL Mean:        {eda.get('scl_mean', 'N/A')} µS")
        lines.append(f"  SCL Std:         {eda.get('scl_std', 'N/A')} µS")
        lines.append(f"  SCL Max:         {eda.get('scl_max', 'N/A')} µS")
        lines.append(f"  SCR Count:       {eda.get('scr_peaks_count', 'N/A')}")
        lines.append(f"  SCR Rate:        {eda.get('scr_rate_per_min', 'N/A')} peaks/min")
        lines.append(f"  Arousal Index:   {eda.get('arousal_index', 'N/A')}")
        lines.append(f"  AUC (EDA):       {eda.get('auc_eda', 'N/A')} µS·s")

    if hrv:
        lines.append("\n── Heart Rate / HRV ────────────────────────────────")
        lines.append(f"  HRV source:      {hrv.get('hrv_source', 'N/A')}")
        lines.append(f"  Mean HR:         {hrv.get('mean_hr', 'N/A')} BPM")
        lines.append(f"  HR Range:        {hrv.get('min_hr', 'N/A')}–{hrv.get('max_hr', 'N/A')} BPM")
        lines.append(f"  SDNN:            {hrv.get('sdnn', 'N/A')} ms")
        lines.append(f"  RMSSD:           {hrv.get('rmssd', 'N/A')} ms")
        lines.append(f"  pNN50:           {hrv.get('pnn50', 'N/A')} %")
        lines.append(f"  LF/HF Ratio:     {hrv.get('lf_hf_ratio', 'N/A')}")
        lines.append(f"  SD1 (Poincaré):  {hrv.get('poincare_sd1', 'N/A')} ms")
        lines.append(f"  SD2 (Poincaré):  {hrv.get('poincare_sd2', 'N/A')} ms")
        lines.append(f"  Sample Entropy:  {hrv.get('sample_entropy', 'N/A')}")
        lines.append(f"  DFA alpha:       {hrv.get('dfa_alpha', 'N/A')}")

    if spo2:
        lines.append("\n── SpO2 ────────────────────────────────────────────")
        lines.append(f"  Mean SpO2:       {spo2.get('spo2_mean', 'N/A')} %")
        lines.append(f"  Min SpO2:        {spo2.get('spo2_min', 'N/A')} %")

    if emotion:
        lines.append("\n── Emotion Proxies (exploratory only) ──────────────")
        lines.append(f"  Arousal:         {emotion.get('arousal', 'N/A')}")
        lines.append(f"  Valence:         {emotion.get('valence', 'N/A')}")
        lines.append(f"  Stress Index:    {emotion.get('stress_index', 'N/A')}")

    lines.append("\n── Output Files ────────────────────────────────────")
    lines.append(f"  {out_dir}/metrics.json")
    lines.append(f"  {out_dir}/metrics.csv")
    lines.append("=" * 60)

    summary_text = "\n".join(lines)
    with open(out_dir / "summary.txt", "w") as f:
        f.write(summary_text)

    return out_dir, flat, summary_text


def get_csv_files():
    """Return all CSV files from uploads/ and the project root."""
    files = sorted(UPLOADS_DIR.glob("*.csv")) + sorted(EMOTION_ROOT.glob("*.csv"))
    return files


def short_name(path):
    """Return a readable short name for a CSV file."""
    name = path.name
    # Strip UUID prefix (36 chars + dash)
    if re.match(r'^[0-9a-f-]{36}-', name):
        name = name[37:]
    return name


def pick_files(files):
    """Interactive file picker."""
    print("\nAvailable CSV files:\n")
    for i, f in enumerate(files, 1):
        size_kb = f.stat().st_size // 1024
        print(f"  [{i:2d}] {short_name(f):<50} ({size_kb} KB)")
    print(f"\n  [A] Run ALL  |  [Q] Quit")
    choice = input("\nEnter number(s) separated by commas, A, or Q: ").strip().upper()
    if choice == "Q":
        return []
    if choice == "A":
        return files
    selected = []
    for part in choice.split(","):
        try:
            idx = int(part.strip()) - 1
            if 0 <= idx < len(files):
                selected.append(files[idx])
        except ValueError:
            pass
    return selected


# ── Main ─────────────────────────────────────────────────────────────────────

def process_file(csv_path, verbose=True):
    name = short_name(csv_path)
    col_map, headers = detect_column_map(csv_path)

    if verbose:
        print(f"\n{'─'*60}")
        print(f"  File:    {name}")
        print(f"  Columns: {headers}")
        print(f"  Mapped:  {col_map}")

    # Check we have at least eda or hr
    if not any(v in ("eda", "hr", "ibi") for v in col_map.values()):
        print(f"  [SKIP] No EDA, HR or IBI column detected.")
        return None, None

    if verbose:
        print(f"  Running analyze.py ...", end=" ", flush=True)

    data, err = run_analyze(csv_path, col_map)

    if err:
        print(f"ERROR\n  {err}")
        return None, None

    if verbose:
        print("done")

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_") + Path(csv_path).stem[-8:]
    out_dir, flat, summary = save_results(run_id, csv_path, data, col_map)

    if verbose:
        print(summary)

    return run_id, flat


def main():
    parser = argparse.ArgumentParser(description="Affective Lab batch runner")
    parser.add_argument("--file",    default=None, help="Run a specific CSV file")
    parser.add_argument("--all",     action="store_true", help="Run all CSV files")
    parser.add_argument("--summary", action="store_true",
                        help="Save combined batch_summary.csv after running all")
    args = parser.parse_args()

    if args.file:
        files = [Path(args.file)]
    elif args.all:
        files = get_csv_files()
        print(f"Found {len(files)} CSV file(s) to process.")
    else:
        # Interactive
        files = get_csv_files()
        if not files:
            print("No CSV files found in uploads/ or the project root.")
            sys.exit(1)
        files = pick_files(files)

    if not files:
        print("No files selected. Exiting.")
        sys.exit(0)

    all_flat = []
    run_ids  = []

    for csv_path in files:
        run_id, flat = process_file(csv_path, verbose=True)
        if run_id:
            flat["_run_id"]    = run_id
            flat["_file"]      = short_name(csv_path)
            flat["_timestamp"] = datetime.now().isoformat()
            all_flat.append(flat)
            run_ids.append(run_id)

    print(f"\n{'='*60}")
    print(f"Completed {len(run_ids)}/{len(files)} file(s).")
    print(f"Results saved to: {RESULTS_DIR}/")
    for rid in run_ids:
        print(f"  → {rid}/")

    if args.summary and all_flat:
        # Collect all keys
        all_keys = ["_file", "_run_id", "_timestamp"]
        for row in all_flat:
            for k in row:
                if k not in all_keys:
                    all_keys.append(k)

        summary_path = RESULTS_DIR / "batch_summary.csv"
        with open(summary_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=all_keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(all_flat)
        print(f"\nBatch summary saved to: {summary_path}")

    print("Done.")


if __name__ == "__main__":
    main()
