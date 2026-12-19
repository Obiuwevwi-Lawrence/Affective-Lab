require('dotenv').config();
const express  = require('express');
const multer   = require('multer');
const cors     = require('cors');
const { v4: uuidv4 } = require('uuid');
const path     = require('path');
const fs       = require('fs');
const { spawn }= require('child_process');
const Anthropic= require('@anthropic-ai/sdk');

const app    = express();
const PORT   = process.env.PORT || 3000;
// The LLM is optional. Set LLM_DISABLED=1 (or leave out the API key) to keep
// all data on this server: column mapping then uses name rules and chat is off.
const LLM_ENABLED = !!process.env.ANTHROPIC_API_KEY && process.env.LLM_DISABLED !== '1';
const client = LLM_ENABLED ? new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY }) : null;

const SIGNAL_TYPES = new Set(['time', 'eda', 'hr', 'ibi', 'spo2', 'emg', 'eeg',
                              'temp', 'resp', 'accel', 'label', 'unknown']);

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

// ─── Rule-based column detection (no data leaves the server) ─────────────────
const NAME_RULES = [
  ['time',  t => t.some(w => ['time', 'timestamp', 'datetime', 'date', 'sec', 'seconds', 'unix', 'epoch'].includes(w))],
  ['ibi',   t => t.some(w => ['ibi', 'rr', 'rri', 'nn', 'interbeat'].includes(w)) || t.join('').includes('interbeat')],
  ['hr',    t => t.includes('hr') || t.includes('bpm') || t.includes('pulse') || (t.includes('heart') && t.includes('rate'))],
  ['eda',   t => t.some(w => ['eda', 'gsr', 'sc', 'scl', 'electrodermal'].includes(w)) || (t.includes('skin') && t.some(w => w.startsWith('conduct')))],
  ['spo2',  t => t.some(w => ['spo2', 'o2sat', 'oxygen'].includes(w))],
  ['temp',  t => t.some(w => w.startsWith('temp'))],
  ['resp',  t => t.some(w => w.startsWith('resp') || w.startsWith('breath'))],
  ['emg',   t => t.includes('emg')],
  ['eeg',   t => t.includes('eeg')],
  ['accel', t => t.some(w => w.startsWith('acc'))],
  ['label', t => t.some(w => ['label', 'class', 'condition', 'emotion', 'state', 'target'].includes(w))],
];

function ruleDetectColumns(headers) {
  const map = {};
  for (const h of headers) {
    const tokens = h.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
    const hit = NAME_RULES.find(([, test]) => test(tokens));
    map[h] = hit ? hit[0] : 'unknown';
  }
  return map;
}

// ─── Claude column detection ──────────────────────────────────────────────────
async function claudeDetectColumns(headers, sampleRows) {
  const prompt = `You are an expert in physiological and affective computing data.

Given CSV headers and sample rows, identify what each column represents.
Headers: ${JSON.stringify(headers)}
Sample rows: ${sampleRows.map(r => JSON.stringify(r)).join('\n')}

Map each header to ONE of these signal types:
- "time"   : timestamp or sample index
- "eda"    : electrodermal activity, GSR, skin conductance, galvanic skin response (e.g. basis_gsr, EDA, GSR, SC)
- "hr"     : heart rate in BPM (e.g. basis_heart_rate, HR, heart_rate)
- "ibi"    : measured beat-to-beat intervals in ms or s (e.g. IBI, RR, RRI, NN)
- "spo2"   : blood oxygen saturation
- "emg"    : electromyography / muscle activity
- "eeg"    : electroencephalography / brain signal
- "temp"   : skin or body temperature
- "resp"   : respiration / breathing
- "accel"  : accelerometer / movement
- "label"  : emotion label, class, condition, arousal/valence annotation (string or numeric category)
- "unknown": anything else (glucose, irrelevant columns, etc.)

Important: glucose_level and similar metabolic readings should be "unknown".
Return ONLY valid JSON: {"col_name": "signal_type", ...}`;

  const msg = await client.messages.create({
    model: 'claude-opus-4-5', max_tokens: 512,
    messages: [{ role: 'user', content: prompt }]
  });
  const match = msg.content[0].text.match(/\{[\s\S]*\}/);
  if (!match) throw new Error('Claude returned invalid JSON');
  const parsed = JSON.parse(match[0]);
  // Keep only real headers and known types; anything else becomes "unknown"
  const map = {};
  for (const h of headers) map[h] = SIGNAL_TYPES.has(parsed[h]) ? parsed[h] : 'unknown';
  return map;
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
  if (LLM_ENABLED) {
    try {
      columnMap = await claudeDetectColumns(headers, allRows.slice(0, 5));
      mappingSource = 'llm';
    } catch (e) {
      mappingWarning = `LLM column detection failed (${e.message}); used name rules instead.`;
    }
  }
  if (!columnMap) columnMap = ruleDetectColumns(headers);

  sessions[sessionId] = { inputPath, headers, columnMap, rows: allRows.length, history: [], lastUsed: Date.now() };

  res.json({
    sessionId, headers, columnMap, mappingSource, mappingWarning, chatEnabled: LLM_ENABLED,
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

  const py = spawn('python3', [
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

  // Without this, a missing python3 binary would crash the whole server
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

  if (!LLM_ENABLED) return res.status(503).json({ error: 'The AI assistant is turned off on this server.' });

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
    const msg = await client.messages.create({
      model: 'claude-opus-4-5', max_tokens: 1024,
      system, messages: session.history
    });
    const reply = msg.content[0].text;
    session.history.push({ role: 'assistant', content: reply });
    if (session.history.length > 40) session.history = session.history.slice(-40);
    res.json({ reply });
  } catch (e) {
    // Remove the unanswered message so the history keeps alternating user/assistant
    session.history.pop();
    res.status(500).json({ error: 'Chat failed', detail: e.message });
  }
});

app.listen(PORT, () => console.log(`🧠 Affective Lab → http://localhost:${PORT}` +
  (LLM_ENABLED ? '' : '  (LLM off: rule-based column mapping, no AI assistant)')));
