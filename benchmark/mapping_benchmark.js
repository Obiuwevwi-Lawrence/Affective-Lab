#!/usr/bin/env node
/*
 * mapping_benchmark.js — accuracy of Affective Lab's column-type detection
 * =======================================================================
 *
 * Scores the same detection code the server uses (lib/columnMapping.js)
 * against labelled CSV headers:
 *   - rules: the offline name rules (always run)
 *   - llm:   the language-model detector, through OpenRouter or Anthropic
 *            (lib/llm.js), run when a key is set unless --no-llm is given.
 *            It sends each case's headers and 5 sample rows, exactly as the
 *            server does. Several models can be compared in one run.
 *
 * Reports column accuracy, the share of files mapped entirely correctly,
 * per-type precision/recall/F1, a confusion matrix and every failure. Errors
 * are split into "missed" (a signal marked unknown: the user must fix it,
 * but nothing wrong is analysed) and "wrong type" (a column analysed as the
 * wrong signal, which is the dangerous case).
 *
 * Usage
 *   node benchmark/mapping_benchmark.js
 *   node benchmark/mapping_benchmark.js --repeats 3 --model claude-sonnet-5-5
 *   node benchmark/mapping_benchmark.js --provider openrouter --repeats 3 \
 *        --model anthropic/claude-sonnet-5.5,openai/gpt-5.4-mini,meta-llama/llama-3.3-70b-instruct
 *   node benchmark/mapping_benchmark.js --csv-dir my_csvs   # real files, see README
 */

const fs = require('fs');
const path = require('path');
const { SIGNAL_TYPES, ruleDetectColumns, llmDetectColumns } = require('../lib/columnMapping');
const llm = require('../lib/llm');

const ROOT = path.resolve(__dirname, '..');
require('dotenv').config({ path: path.join(ROOT, '.env'), quiet: true });

function parseArgs(argv) {
  const args = { cases: path.join(__dirname, 'mapping_cases.json'), repeats: 1, llm: true,
                 provider: null, models: null, csvDir: null, out: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--cases') args.cases = argv[++i];
    else if (a === '--csv-dir') args.csvDir = argv[++i];
    else if (a === '--repeats') args.repeats = Math.max(1, parseInt(argv[++i], 10) || 1);
    else if (a === '--model' || a === '--models') args.models = argv[++i].split(',').map(m => m.trim()).filter(Boolean);
    else if (a === '--provider') args.provider = argv[++i];
    else if (a === '--no-llm') args.llm = false;
    else if (a === '--out') args.out = argv[++i];
    else if (a === '--help' || a === '-h') {
      console.log('Usage: node benchmark/mapping_benchmark.js [--cases FILE] [--csv-dir DIR] ' +
                  '[--repeats N] [--provider openrouter|anthropic] [--model ID[,ID...]] [--no-llm] [--out DIR]');
      process.exit(0);
    } else throw new Error(`Unknown option ${a}`);
  }
  return args;
}

// Real CSVs: DIR/truth.json maps file name -> { column: type }
function loadCsvDir(dir) {
  const truth = JSON.parse(fs.readFileSync(path.join(dir, 'truth.json'), 'utf8'));
  return Object.entries(truth).map(([file, colTruth]) => {
    const lines = fs.readFileSync(path.join(dir, file), 'utf8').trim().split(/\r?\n/);
    const headers = lines[0].split(',').map(h => h.trim());
    const rows = lines.slice(1, 6).map(l => {
      const v = l.split(',');
      return Object.fromEntries(headers.map((h, i) => [h, (v[i] ?? '').trim()]));
    });
    for (const h of headers) if (!(h in colTruth)) colTruth[h] = 'unknown';
    return { name: file, note: 'real file', headers, rows, truth: colTruth };
  });
}

function validateCases(cases) {
  for (const c of cases) {
    for (const [h, t] of Object.entries(c.truth)) {
      if (!SIGNAL_TYPES.has(t)) throw new Error(`Case ${c.name}: unknown truth type "${t}" for ${h}`);
    }
  }
}

function score(cases, predictions) {
  const types = [...SIGNAL_TYPES];
  const confusion = Object.fromEntries(types.map(t => [t, Object.fromEntries(types.map(u => [u, 0]))]));
  let correct = 0, total = 0, missed = 0, wrongType = 0, falseSignal = 0, filesCorrect = 0;
  const failures = [];
  cases.forEach((c, i) => {
    let allOk = true;
    for (const h of c.headers) {
      const truth = c.truth[h];
      const pred = predictions[i][h] ?? 'unknown';
      confusion[truth][pred] += 1;
      total += 1;
      if (pred === truth) { correct += 1; continue; }
      allOk = false;
      let kind;
      if (pred === 'unknown') { missed += 1; kind = 'missed'; }
      else if (truth === 'unknown') { falseSignal += 1; kind = 'non-signal analysed'; }
      else { wrongType += 1; kind = 'wrong type'; }
      failures.push({ case: c.name, column: h, truth, predicted: pred, kind });
    }
    if (allOk) filesCorrect += 1;
  });
  const perType = {};
  for (const t of types) {
    const tp = confusion[t][t];
    const fn = types.reduce((s, u) => s + (u === t ? 0 : confusion[t][u]), 0);
    const fp = types.reduce((s, u) => s + (u === t ? 0 : confusion[u][t]), 0);
    if (tp + fn + fp === 0) continue;
    const precision = tp + fp ? tp / (tp + fp) : null;
    const recall = tp + fn ? tp / (tp + fn) : null;
    const f1 = precision && recall ? 2 * precision * recall / (precision + recall) : 0;
    perType[t] = { support: tp + fn, precision, recall, f1 };
  }
  return { total, correct, accuracy: correct / total, filesCorrect, files: cases.length,
           missed, wrongType, falseSignal, perType, confusion, failures };
}

const pct = v => (v == null ? '–' : `${(v * 100).toFixed(1)}%`);

function markdown(results, meta) {
  const L = ['# Column-mapping benchmark', '',
             `Generated ${meta.when}. ${meta.files} files, ${meta.columns} columns ` +
             `(${meta.source}).`, ''];
  L.push('| Method | Column accuracy | Files fully correct | Missed (marked unknown) | Wrong signal type | Non-signal analysed |',
         '|---|---|---|---|---|---|');
  for (const r of results) {
    const s = r.score;
    L.push(`| ${r.label} | ${pct(s.accuracy)} (${s.correct}/${s.total}) | ${s.filesCorrect}/${s.files} | ` +
           `${s.missed} | ${s.wrongType} | ${s.falseSignal} |`);
  }
  const multi = results.filter(r => r.meanAccuracy != null);
  if (multi.length) {
    L.push('', '## Language models over all runs', '',
           '| Model | Mean column accuracy [min, max] | Mean files fully correct | Mean missed | Mean wrong signal type | Mean non-signal analysed | Same answer in every run | Failed calls (name rules used) |',
           '|---|---|---|---|---|---|---|---|');
    for (const r of multi) {
      L.push(`| ${r.model} | ${pct(r.meanAccuracy)} [${pct(r.minAccuracy)}, ${pct(r.maxAccuracy)}] | ` +
             `${r.meanFilesCorrect.toFixed(1)}/${r.score.files} | ${r.meanMissed.toFixed(1)} | ${r.meanWrongType.toFixed(1)} | ${r.meanFalseSignal.toFixed(1)} | ` +
             `${r.consistency == null ? '–' : pct(r.consistency)} | ${r.failedCalls} |`);
    }
  }
  for (const r of results) {
    L.push('', `## ${r.label}`, '');
    if (r.consistency != null) L.push(`Agreement between repeated runs: ${pct(r.consistency)} of columns got the same type every time.`, '');
    L.push('| Type | Support | Precision | Recall | F1 |', '|---|---|---|---|---|');
    for (const [t, m] of Object.entries(r.score.perType)) {
      L.push(`| ${t} | ${m.support} | ${pct(m.precision)} | ${pct(m.recall)} | ${pct(m.f1)} |`);
    }
    L.push('', '### Failures', '');
    if (!r.score.failures.length) L.push('None.');
    else {
      L.push('| Case | Column | Correct | Predicted | Kind |', '|---|---|---|---|---|');
      for (const f of r.score.failures) {
        L.push(`| ${f.case} | \`${f.column}\` | ${f.truth} | ${f.predicted} | ${f.kind} |`);
      }
    }
  }
  return L.join('\n') + '\n';
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  let cases, source;
  if (args.csvDir) { cases = loadCsvDir(args.csvDir); source = `real CSV files in ${args.csvDir}`; }
  else { cases = JSON.parse(fs.readFileSync(args.cases, 'utf8')).cases; source = 'hand-made cases, synthetic values'; }
  validateCases(cases);

  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace('T', '_').slice(0, 15);
  const outDir = args.out || path.join(__dirname, 'results', `mapping_${stamp}`);
  fs.mkdirSync(outDir, { recursive: true });

  const results = [];
  const predRows = [];
  const rulePreds = cases.map(c => ruleDetectColumns(c.headers));
  results.push({ label: 'Name rules (offline)', score: score(cases, rulePreds) });
  cases.forEach((c, i) => c.headers.forEach(h =>
    predRows.push([c.name, h, c.truth[h], 'rules', 1, rulePreds[i][h]])));

  const cfg = llm.getConfig(args.provider ? { ...process.env, LLM_PROVIDER: args.provider } : process.env);
  const models = args.models || [cfg.model];
  if (args.llm && cfg.enabled) {
    for (const model of models) {
      const runs = [];
      let failed = 0;
      for (let r = 0; r < args.repeats; r++) {
        const preds = [];
        for (const c of cases) {
          try {
            preds.push(await llmDetectColumns(c.headers, c.rows, { provider: cfg.provider, model }));
          } catch (e) {
            failed += 1;
            console.error(`  ${model} failed on ${c.name}: ${e.message}`);
            // As in the app: a failed call falls back to the name rules
            preds.push(ruleDetectColumns(c.headers));
          }
        }
        runs.push(preds);
        cases.forEach((c, i) => c.headers.forEach(h =>
          predRows.push([c.name, h, c.truth[h], `llm:${model}`, r + 1, preds[i][h]])));
        console.log(`${model}: run ${r + 1}/${args.repeats} done`);
      }
      const scores = runs.map(p => score(cases, p));
      // Report the first run in detail; average accuracy and consistency across runs
      let same = 0, total = 0;
      cases.forEach((c, i) => c.headers.forEach(h => {
        total += 1;
        if (runs.every(p => p[i][h] === runs[0][i][h])) same += 1;
      }));
      const accs = scores.map(x => x.accuracy);
      const meanAcc = accs.reduce((s, x) => s + x, 0) / accs.length;
      results.push({
        label: `${model} (${cfg.providerName})` + (args.repeats > 1 ? `, run 1 of ${args.repeats}` : ''),
        model, score: scores[0], consistency: args.repeats > 1 ? same / total : null,
        meanAccuracy: meanAcc, minAccuracy: Math.min(...accs), maxAccuracy: Math.max(...accs),
        meanMissed: scores.reduce((s, x) => s + x.missed, 0) / scores.length,
        meanWrongType: scores.reduce((s, x) => s + x.wrongType, 0) / scores.length,
        meanFalseSignal: scores.reduce((s, x) => s + x.falseSignal, 0) / scores.length,
        meanFilesCorrect: scores.reduce((s, x) => s + x.filesCorrect, 0) / scores.length,
        failedCalls: failed,
      });
    }
  } else if (args.llm) {
    console.log('No language-model key set (OPENROUTER_API_KEY or ANTHROPIC_API_KEY): only the offline name rules were scored.');
  }

  const meta = { when: new Date().toISOString().slice(0, 16).replace('T', ' '), files: cases.length,
                 columns: cases.reduce((s, c) => s + c.headers.length, 0), source };
  fs.writeFileSync(path.join(outDir, 'mapping_summary.md'), markdown(results, meta));
  const csvEsc = v => `"${String(v).replace(/"/g, '""')}"`;
  fs.writeFileSync(path.join(outDir, 'mapping_predictions.csv'),
    ['case,column,truth,method,run,predicted', ...predRows.map(r => r.map(csvEsc).join(','))].join('\n') + '\n');
  fs.writeFileSync(path.join(outDir, 'mapping_metrics.json'),
    JSON.stringify(results.map(r => ({ label: r.label, model: r.model ?? null, consistency: r.consistency ?? null,
      meanAccuracy: r.meanAccuracy ?? null, minAccuracy: r.minAccuracy ?? null, maxAccuracy: r.maxAccuracy ?? null,
      meanMissed: r.meanMissed ?? null, meanWrongType: r.meanWrongType ?? null, meanFalseSignal: r.meanFalseSignal ?? null, meanFilesCorrect: r.meanFilesCorrect ?? null,
      failedCalls: r.failedCalls ?? null, ...r.score })), null, 1));

  for (const r of results) {
    const s = r.score;
    console.log(`${r.label}: ${pct(s.accuracy)} of columns, ${s.filesCorrect}/${s.files} files fully correct, ` +
                `${s.missed} missed, ${s.wrongType} wrong type, ${s.falseSignal} non-signal analysed`);
  }
  console.log(`Results: ${outDir}`);
}

main().catch(e => { console.error(e); process.exit(1); });
