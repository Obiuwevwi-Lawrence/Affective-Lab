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
const client = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

app.use(cors());
app.use(express.json({ limit: '50mb' }));
app.use(express.static(path.join(__dirname, 'public')));

['uploads'].forEach(d => fs.mkdirSync(path.join(__dirname, d), { recursive: true }));

const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, 'uploads/'),
  filename:    (req, file, cb) => cb(null, `${uuidv4()}-${file.originalname}`)
});
const upload = multer({ storage });

const sessions = {};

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
  return JSON.parse(match[0]);
}

// ─── STEP 1: Upload → preview + column map ───────────────────────────────────
app.post('/upload', upload.single('csvfile'), async (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });

  const sessionId = uuidv4();
  const inputPath = path.resolve(req.file.path);

  let headers = [], allRows = [];
  try {
    const raw   = fs.readFileSync(inputPath, 'utf8');
    const lines = raw.trim().split('\n');
    headers = lines[0].split(',').map(h => h.trim());
    allRows = lines.slice(1).map(line => {
      const vals = line.split(',');
      return Object.fromEntries(headers.map((h, i) => [h, vals[i]?.trim() ?? '']));
    });
  } catch (e) {
    return res.status(400).json({ error: 'Failed to parse CSV', detail: e.message });
  }

  let columnMap = {};
  try {
    columnMap = await claudeDetectColumns(headers, allRows.slice(0, 5));
  } catch (e) {
    return res.status(500).json({ error: 'Column detection failed', detail: e.message });
  }

  sessions[sessionId] = { inputPath, columnMap, rows: allRows.length, history: [] };

  res.json({
    sessionId, headers, columnMap,
    totalRows: allRows.length,
    previewRows: allRows.slice(0, 10)
  });
});

// ─── STEP 2: Run analysis ─────────────────────────────────────────────────────
app.post('/analyze', async (req, res) => {
  const { sessionId, selectedAnalyses } = req.body;
  if (!sessionId) return res.status(400).json({ error: 'Missing sessionId' });

  const session = sessions[sessionId];
  if (!session) return res.status(404).json({ error: 'Session not found' });

  const py = spawn('python3', [
    path.join(__dirname, 'python', 'analyze.py'),
    session.inputPath,
    sessionId,
    JSON.stringify(session.columnMap),
    JSON.stringify(selectedAnalyses || [])
  ]);

  let stdout = '', stderr = '';
  py.stdout.on('data', d => { stdout += d.toString(); });
  py.stderr.on('data', d => { stderr += d.toString(); });

  py.on('close', code => {
    if (code !== 0) return res.status(500).json({ error: 'Analysis failed', detail: stderr });
    let results;
    try { results = JSON.parse(stdout); }
    catch (e) { return res.status(500).json({ error: 'Parse error', raw: stdout.slice(0, 500) }); }

    session.metrics          = results.metrics;
    session.crossPlots       = results.cross_plots;
    session.samplingRate     = results.sampling_rate;
    session.selectedAnalyses = selectedAnalyses;

    res.json({ sessionId, results });
  });
});

// ─── Chatbot ──────────────────────────────────────────────────────────────────
app.post('/chat', async (req, res) => {
  const { sessionId, message } = req.body;
  if (!sessionId || !message) return res.status(400).json({ error: 'Missing fields' });

  const session = sessions[sessionId];
  if (!session) return res.status(404).json({ error: 'Session not found' });

  const system = `You are an expert in affective computing and psychophysiology helping a researcher.
Detected signals: ${JSON.stringify(session.columnMap)}
Sampling rate: ${session.samplingRate || '?'} Hz | Data points: ${session.rows}
Analyses run: ${JSON.stringify(session.selectedAnalyses || [])}
Metrics: ${JSON.stringify(session.metrics || {}, null, 2)}
Cross-signal correlations: ${JSON.stringify(session.crossPlots?.correlation || {}, null, 2)}
Answer clearly and concisely. If a signal wasn't analyzed, say so.`;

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
    res.status(500).json({ error: 'Chat failed', detail: e.message });
  }
});

app.listen(PORT, () => console.log(`🧠 Affective Lab → http://localhost:${PORT}`));
