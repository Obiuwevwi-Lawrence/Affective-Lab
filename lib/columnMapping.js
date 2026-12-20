// Column-type detection shared by the server and benchmark/mapping_benchmark.js

const SIGNAL_TYPES = new Set(['time', 'eda', 'hr', 'ibi', 'spo2', 'emg', 'eeg',
                              'temp', 'resp', 'accel', 'label', 'unknown']);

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
async function claudeDetectColumns(client, headers, sampleRows, model = 'claude-opus-4-5') {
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
    model, max_tokens: 512,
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

module.exports = { SIGNAL_TYPES, NAME_RULES, ruleDetectColumns, claudeDetectColumns };
