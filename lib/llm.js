// Optional language-model access for column mapping and the AI assistant.
//
// Two providers:
//   openrouter  one key for many models (Claude, GPT, Gemini, Llama, ...)
//               https://openrouter.ai, OpenAI-compatible chat API
//   anthropic   Claude models directly from Anthropic
//
// Settings come from environment variables, normally kept in .env, and can be
// changed from the app's AI settings panel (which rewrites .env):
//   LLM_PROVIDER        openrouter | anthropic | off  (default: whichever key is set)
//   OPENROUTER_API_KEY  key for OpenRouter
//   ANTHROPIC_API_KEY   key for Anthropic
//   LLM_MODEL           model id, e.g. anthropic/claude-sonnet-5.5 on OpenRouter
//   LLM_DISABLED=1      turn everything off whatever else is set
// With no key the app works fully offline: name rules map the columns and the
// assistant is off.

const fs = require('fs');
const path = require('path');

const ENV_FILE = path.join(__dirname, '..', '.env');
const OPENROUTER_URL = 'https://openrouter.ai/api/v1';

const PROVIDERS = {
  openrouter: { name: 'OpenRouter', keyVar: 'OPENROUTER_API_KEY', defaultModel: 'anthropic/claude-sonnet-5.5' },
  anthropic:  { name: 'Anthropic',  keyVar: 'ANTHROPIC_API_KEY',  defaultModel: 'claude-sonnet-5-5' },
};

function getConfig(env = process.env) {
  let provider = (env.LLM_PROVIDER || '').toLowerCase();
  if (!provider) provider = env.OPENROUTER_API_KEY ? 'openrouter' : env.ANTHROPIC_API_KEY ? 'anthropic' : 'off';
  const p = PROVIDERS[provider];
  const key = p ? env[p.keyVar] || '' : '';
  const enabled = !!p && !!key && env.LLM_DISABLED !== '1';
  return {
    enabled,
    provider: p ? provider : 'off',
    providerName: p ? p.name : 'none',
    model: (p && env.LLM_MODEL) || (p ? p.defaultModel : ''),
    hasKey: !!key,
    keyHint: key ? `…${key.slice(-4)}` : '',
    // last 4 characters of each saved key, so the settings panel can say one is kept
    savedKeys: Object.fromEntries(Object.entries(PROVIDERS)
      .map(([k, q]) => [k, env[q.keyVar] ? `…${env[q.keyVar].slice(-4)}` : ''])),
  };
}

function apiKey(provider) {
  return process.env[PROVIDERS[provider].keyVar];
}

let anthropicClient = null, anthropicKey = null;
function anthropic() {
  const key = apiKey('anthropic');
  if (!anthropicClient || anthropicKey !== key) {
    const Anthropic = require('@anthropic-ai/sdk');
    anthropicClient = new Anthropic({ apiKey: key });
    anthropicKey = key;
  }
  return anthropicClient;
}

// One chat completion. messages: [{role: 'user'|'assistant', content}]
// maxTokens is a ceiling, not a target: reasoning models spend part of it
// thinking before they answer, so keep it generous.
async function complete({ system, messages, maxTokens = 4096, model, provider }, cfg = getConfig()) {
  provider = provider || cfg.provider;
  model = model || cfg.model;
  if (provider === 'anthropic') {
    const msg = await anthropic().messages.create({
      model, max_tokens: maxTokens, messages, ...(system ? { system } : {}),
    });
    return msg.content.map(b => b.text || '').join('');
  }
  if (provider === 'openrouter') {
    const body = {
      model, max_tokens: maxTokens,
      messages: [...(system ? [{ role: 'system', content: system }] : []), ...messages],
    };
    const resp = await fetch(`${OPENROUTER_URL}/chat/completions`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${apiKey('openrouter')}`,
        'Content-Type': 'application/json',
        'X-Title': 'Affective Lab',
      },
      body: JSON.stringify(body),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok || data.error) {
      throw new Error(data.error?.message || `OpenRouter returned HTTP ${resp.status}`);
    }
    const choice = data.choices?.[0];
    const text = choice?.message?.content;
    if (!text) {
      throw new Error(choice?.finish_reason === 'length'
        ? 'The model used its whole token limit before answering (reasoning models need more room)'
        : 'The model returned an empty answer');
    }
    return text;
  }
  throw new Error('No language model is configured');
}

// Models offered by OpenRouter (public list, no key needed)
async function listModels() {
  const resp = await fetch(`${OPENROUTER_URL}/models`);
  if (!resp.ok) throw new Error(`OpenRouter returned HTTP ${resp.status}`);
  const data = await resp.json();
  return (data.data || []).map(m => ({ id: m.id, name: m.name || m.id }))
    .sort((a, b) => a.id.localeCompare(b.id));
}

// Write settings to .env and apply them to this process.
// updates: { NAME: value } (empty string or null removes the line)
function saveEnv(updates, file = ENV_FILE) {
  const lines = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').split(/\r?\n/) : [];
  const done = new Set();
  const out = [];
  for (const line of lines) {
    const m = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=/);
    if (m && m[1] in updates) {
      done.add(m[1]);
      const v = updates[m[1]];
      if (v !== '' && v != null) out.push(`${m[1]}=${v}`);
    } else out.push(line);
  }
  for (const [k, v] of Object.entries(updates)) {
    if (!done.has(k) && v !== '' && v != null) out.push(`${k}=${v}`);
  }
  while (out.length && out[out.length - 1] === '') out.pop();
  fs.writeFileSync(file, out.join('\n') + '\n', { mode: 0o600 });
  for (const [k, v] of Object.entries(updates)) {
    if (v === '' || v == null) delete process.env[k];
    else process.env[k] = String(v);
  }
}

module.exports = { PROVIDERS, getConfig, complete, listModels, saveEnv, ENV_FILE };
