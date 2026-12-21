require('dotenv').config({ quiet: true });
const express  = require('express');
const multer   = require('multer');
const cors     = require('cors');
const { v4: uuidv4 } = require('uuid');
const path     = require('path');
const fs       = require('fs');
const { spawn }= require('child_process');
const { SIGNAL_TYPES, ruleDetectColumns, llmDetectColumns } = require('./lib/columnMapping');
const llm      = require('./lib/llm');

const app    = express();
const PORT   = process.env.PORT || 3000;
// HOST=127.0.0.1 (set by the launcher) keeps the app reachable from this computer only
const HOST   = process.env.HOST || undefined;
// The launcher points PYTHON at its own virtual environment
const PYTHON = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
// The LLM is optional (see lib/llm.js). With no key, or LLM_DISABLED=1, all
// data stays on this computer: column mapping uses name rules and chat is off.
// Settings can be changed while the app runs, from its AI settings panel.
const llmConfig = () => llm.getConfig();


app.use(cors());
app.use(express.json({ limit: '50mb' }));
app.use(express.static(path.join(__dirname, 'public')));

['uploads'].forEach(d => fs.mkdirSync(path.join(__dirname, d), { recursive: true }));

const MAX_UPLOAD_MB      = 100;
const ANALYSIS_TIMEOUT_MS = 5 * 60 * 1000;
const SESSION_TTL_MS      = 6 * 60 * 60 * 1000;

const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, path.join(__dirname, 'uploads')),
  filename:    (req, file, cb) => {
    // Keep only a safe base name so a crafted filename cannot escape uploads/
    const base = path.basename(file.originalname).replace(/[^\w.\-]/g, '_');
    cb(null, `${uuidv4()}-${base}`);
  }
});
const upload = multer({
  storage,
  limits: { fileSize: MAX_UPLOAD_MB * 1024 * 1024 },
  fileFilter: (req, file, cb) => {
    if (path.extname(file.originalname).toLowerCase() !== '.csv') {
      return cb(new Error('Only .csv files are accepted'));
    }
    cb(null, true);
  }
});

const sessions = {};

// Drop sessions that have been idle too long so memory does not grow forever
setInterval(() => {
  const now = Date.now();
  for (const [id, s] of Object.entries(sessions)) {
    if (now - s.lastUsed > SESSION_TTL_MS) {
      fs.unlink(s.inputPath, () => {});   // don't keep uploaded data longer than the session
      delete sessions[id];
    }
  }
}, 60 * 60 * 1000).unref();

function getSession(id) {
  const s = sessions[id];
  if (s) s.lastUsed = Date.now();
  return s;
}

// ─── STEP 1: Upload → preview + column map ───────────────────────────────────
app.post('/upload', (req, res, next) => {
  upload.single('csvfile')(req, res, err => {
    if (err) return res.status(400).json({ error: 'Upload rejected', detail: err.message });
    next();
  });
}, async (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });

  const sessionId = uuidv4();
  const inputPath = path.resolve(req.file.path);

  let headers = [], allRows = [];
  try {
    const raw   = fs.readFileSync(inputPath, 'utf8');
    const lines = raw.trim().split(/\r?\n/);
    if (lines.length < 2) throw new Error('CSV needs a header row and at least one data row');
    headers = lines[0].split(',').map(h => h.trim());
    allRows = lines.slice(1).map(line => {
      const vals = line.split(',');
      return Object.fromEntries(headers.map((h, i) => [h, vals[i]?.trim() ?? '']));
    });
  } catch (e) {
    return res.status(400).json({ error: 'Failed to parse CSV', detail: e.message });
  }

  let columnMap, mappingSource = 'rules', mappingWarning;
  const cfg = llmConfig();
  if (cfg.enabled) {
    try {
      columnMap = await llmDetectColumns(headers, allRows.slice(0, 5));
      mappingSource = 'llm';
    } catch (e) {
      mappingWarning = `LLM column detection failed (${e.message}); used name rules instead.`;
    }
  }
  if (!columnMap) columnMap = ruleDetectColumns(headers);

  sessions[sessionId] = { inputPath, headers, columnMap, rows: allRows.length, history: [], lastUsed: Date.now() };

  res.json({
    sessionId, headers, columnMap, mappingSource, mappingWarning, chatEnabled: cfg.enabled,
    llm: { provider: cfg.provider, providerName: cfg.providerName, model: cfg.model },
    totalRows: allRows.length,
    previewRows: allRows.slice(0, 10)
  });
});

// ─── STEP 2: Run analysis ─────────────────────────────────────────────────────
app.post('/analyze', async (req, res) => {
  const { sessionId, selectedAnalyses, columnMap } = req.body;
  if (!sessionId) return res.status(400).json({ error: 'Missing sessionId' });

  const session = getSession(sessionId);
  if (!session) return res.status(404).json({ error: 'Session not found' });

  // Apply the user's corrections to the detected column types
  if (columnMap && typeof columnMap === 'object') {
    const corrected = {};
    for (const h of session.headers) {
      const t = columnMap[h] ?? session.columnMap[h] ?? 'unknown';
      if (!SIGNAL_TYPES.has(t)) return res.status(400).json({ error: `Unknown signal type "${t}" for column "${h}"` });
      corrected[h] = t;
    }
    session.columnMap = corrected;
  }

  const py = spawn(PYTHON, [
    path.join(__dirname, 'python', 'analyze.py'),
    session.inputPath,
    sessionId,
    JSON.stringify(session.columnMap),
    JSON.stringify(selectedAnalyses || [])
  ]);

  let stdout = '', stderr = '', done = false;
  const finish = (status, body) => {
    if (done) return;
    done = true;
    clearTimeout(timer);
    res.status(status).json(body);
  };
  const timer = setTimeout(() => {
    py.kill('SIGKILL');
    finish(504, { error: 'Analysis timed out' });
  }, ANALYSIS_TIMEOUT_MS);

  py.stdout.on('data', d => { stdout += d.toString(); });
  py.stderr.on('data', d => { stderr += d.toString(); });

  // Without this, a missing Python binary would crash the whole server
  py.on('error', err => finish(500, { error: 'Could not start Python', detail: err.message }));

  py.on('close', code => {
    if (done) return;
    if (code !== 0) {
      // analyze.py reports its own errors as JSON on stdout
      let message = 'Analysis failed';
      try { message = JSON.parse(stdout).error || message; } catch (_) {}
      return finish(500, { error: message, detail: stderr.slice(-2000) });
    }
    let results;
    try { results = JSON.parse(stdout); }
    catch (e) { return finish(500, { error: 'Parse error', raw: stdout.slice(0, 500) }); }

    session.metrics          = results.metrics;
    session.crossPlots       = results.cross_plots;
    session.samplingRate     = results.sampling_rate;
    session.selectedAnalyses = selectedAnalyses;

    finish(200, { sessionId, results });
  });
});

// ─── Chatbot ──────────────────────────────────────────────────────────────────
app.post('/chat', async (req, res) => {
  const { sessionId, message } = req.body;
  if (!sessionId || !message) return res.status(400).json({ error: 'Missing fields' });

  if (!llmConfig().enabled) return res.status(503).json({ error: 'The AI assistant is turned off. Add a key in AI settings to use it.' });

  const session = getSession(sessionId);
  if (!session) return res.status(404).json({ error: 'Session not found' });

  const system = `You help a researcher understand the output of a physiological signal analysis.

Rules:
- Base every statement on the metrics below. Quote the numbers you rely on. If a metric is missing or null, say it was not computed and why if a note explains it; never estimate it yourself.
- Respect the validity and quality notes (eda_validity_note, eda_quality_note, scr_note, hrv_note, hr_variability_note). If HRV is "hr_derived", say it is an approximation from averaged heart rate.
- The emotion, arousal and stress values are exploratory proxies from simple rules, not validated measurements. Say so whenever you mention them.
- Do not diagnose, give medical advice, or claim what a person felt. Suggest a qualified professional for health questions.
- Say when you are unsure. Keep answers concise.

Signals (column -> type): ${JSON.stringify(session.columnMap)}
Sampling rate: ${session.samplingRate || '?'} Hz | Rows: ${session.rows}
Analyses run: ${JSON.stringify(session.selectedAnalyses || [])}
Metrics: ${JSON.stringify(session.metrics || {}, null, 2)}
Cross-signal correlations: ${JSON.stringify(session.crossPlots?.correlation || {}, null, 2)}`;

  session.history.push({ role: 'user', content: message });

  try {
    const reply = await llm.complete({ system, messages: session.history, maxTokens: 4096 });
    session.history.push({ role: 'assistant', content: reply });
    if (session.history.length > 40) session.history = session.history.slice(-40);
    res.json({ reply });
  } catch (e) {
    // Remove the unanswered message so the history keeps alternating user/assistant
    session.history.pop();
    res.status(500).json({ error: 'Chat failed', detail: e.message });
  }
});

// ─── AI settings (this computer only) ────────────────────────────────────────
// Keys are written to .env next to the app. These routes refuse requests from
// other machines, so a server shared on a network cannot be reconfigured.
function localOnly(req, res, next) {
  const ip = req.socket.remoteAddress || '';
  if (['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(ip)) return next();
  res.status(403).json({ error: 'AI settings can only be changed on the computer running Affective Lab.' });
}

app.get('/settings/llm', localOnly, (req, res) => {
  res.json({ ...llmConfig(), providers: Object.fromEntries(
    Object.entries(llm.PROVIDERS).map(([k, p]) => [k, { name: p.name, defaultModel: p.defaultModel }])) });
});

app.get('/settings/llm/models', localOnly, async (req, res) => {
  try { res.json({ models: await llm.listModels() }); }
  catch (e) { res.status(502).json({ error: 'Could not load the model list', detail: e.message }); }
});

// Body: { provider: 'off'|'openrouter'|'anthropic', apiKey?, model?, test? }
// An empty apiKey keeps the saved one. test: true checks the key and model
// with a one-word request before saving.
app.post('/settings/llm', localOnly, async (req, res) => {
  const { provider, apiKey, model, test } = req.body || {};
  if (provider === 'off') {
    llm.saveEnv({ LLM_PROVIDER: 'off' });
    return res.json(llmConfig());
  }
  const p = llm.PROVIDERS[provider];
  if (!p) return res.status(400).json({ error: `Unknown provider "${provider}"` });
  const key = (apiKey || '').trim() || process.env[p.keyVar];
  if (!key) return res.status(400).json({ error: `Paste your ${p.name} API key first.` });
  if (/\s/.test(key)) return res.status(400).json({ error: 'The key contains spaces; copy it again.' });
  const chosen = (model || '').trim() || p.defaultModel;

  if (test) {
    const saved = process.env[p.keyVar];
    process.env[p.keyVar] = key;
    try {
      await llm.complete({ provider, model: chosen, maxTokens: 2048,
                           messages: [{ role: 'user', content: 'Reply with the word OK.' }] });
    } catch (e) {
      if (saved === undefined) delete process.env[p.keyVar]; else process.env[p.keyVar] = saved;
      return res.status(400).json({ error: `The test request failed: ${e.message}` });
    }
  }
  llm.saveEnv({ LLM_PROVIDER: provider, [p.keyVar]: key, LLM_MODEL: chosen, LLM_DISABLED: '' });
  res.json(llmConfig());
});

app.listen(PORT, HOST, () => {
  const cfg = llmConfig();
  console.log(`🧠 Affective Lab → http://localhost:${PORT}` + (cfg.enabled
    ? `  (AI on: ${cfg.model} via ${cfg.providerName})`
    : '  (AI off: rule-based column mapping, no AI assistant)'));
});
