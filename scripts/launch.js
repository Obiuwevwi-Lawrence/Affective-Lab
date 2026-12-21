#!/usr/bin/env node
/*
 * Affective Lab launcher: sets everything up and starts the app in one step.
 *
 * The double-click files in the project folder run this script:
 *   Start-Affective-Lab-Windows.bat, Start-Affective-Lab-macOS.command,
 *   start-affective-lab-linux.sh
 *
 * First run: creates a private Python environment in .venv, installs the
 * Python and Node packages, then starts the app. Later runs skip the install
 * unless the requirements changed. The app listens on this computer only
 * (127.0.0.1) and opens in the default browser.
 *
 * Options: --no-browser (do not open a browser), --port N (first port to try)
 */
'use strict';
const { spawn, spawnSync } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const net = require('net');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const VENV = path.join(ROOT, '.venv');
const IS_WIN = process.platform === 'win32';
const VENV_PY = IS_WIN ? path.join(VENV, 'Scripts', 'python.exe') : path.join(VENV, 'bin', 'python');
const PY_REQS = path.join(ROOT, 'python', 'requirements.txt');
const NODE_LOCK = path.join(ROOT, 'package-lock.json');
const STAMP = path.join(VENV, '.affective-lab-installed');
const MIN_PY = [3, 10];
const PY_DOWNLOAD = 'https://www.python.org/downloads/';

const args = process.argv.slice(2);
const OPEN_BROWSER = !args.includes('--no-browser');
const portArg = args.indexOf('--port');
const FIRST_PORT = portArg >= 0 ? Number(args[portArg + 1]) : Number(process.env.PORT) || 3000;

function say(msg = '') { console.log(msg); }

function step(msg) { say(`\n▶ ${msg}`); }

function fail(msg, link) {
  say(`\n✖ ${msg}`);
  if (link) {
    say(`  Opening ${link} in your browser.`);
    openUrl(link);
  }
  say('\nWhen that is fixed, start Affective Lab again.');
  process.exit(1);
}

function openUrl(url) {
  if (!OPEN_BROWSER) return;
  const [cmd, cmdArgs] = IS_WIN ? ['cmd', ['/c', 'start', '', url]]
    : process.platform === 'darwin' ? ['open', [url]] : ['xdg-open', [url]];
  try {
    spawn(cmd, cmdArgs, { stdio: 'ignore', detached: true }).unref();
  } catch (_) {
    say(`  Please open ${url} yourself.`);
  }
}

function run(cmd, cmdArgs, opts = {}) {
  return spawnSync(cmd, cmdArgs, { cwd: ROOT, stdio: 'inherit', shell: IS_WIN && opts.shell, ...opts });
}

// ── Python ──────────────────────────────────────────────────────────────────
function pythonVersion(cmd, preArgs) {
  const r = spawnSync(cmd, [...preArgs, '-c', 'import sys; print(sys.version_info[0], sys.version_info[1])'],
    { encoding: 'utf8' });
  if (r.status !== 0 || !r.stdout) return null;
  const [major, minor] = r.stdout.trim().split(/\s+/).map(Number);
  return Number.isFinite(major) ? [major, minor] : null;
}

function findPython() {
  // On Windows, "python" may be a Microsoft Store placeholder; the "py" launcher
  // installed by python.org is more reliable, so try it first.
  const candidates = IS_WIN ? [['py', ['-3']], ['python', []], ['python3', []]]
    : [['python3', []], ['python', []]];
  let tooOld = null;
  for (const [cmd, preArgs] of candidates) {
    const v = pythonVersion(cmd, preArgs);
    if (!v) continue;
    if (v[0] > MIN_PY[0] || (v[0] === MIN_PY[0] && v[1] >= MIN_PY[1])) return { cmd, preArgs, v };
    tooOld = v;
  }
  if (tooOld) {
    fail(`Python ${tooOld.join('.')} is installed, but Affective Lab needs Python ${MIN_PY.join('.')} or newer.\n` +
      '  Please install the latest Python from python.org.', PY_DOWNLOAD);
  }
  fail('Python is not installed (or not on the PATH).\n' +
    '  Please install it from python.org.' +
    (IS_WIN ? '\n  In the installer, tick "Add python.exe to PATH" before clicking Install.' : ''),
    PY_DOWNLOAD);
}

function fingerprint() {
  const h = crypto.createHash('sha256');
  for (const f of [PY_REQS, NODE_LOCK]) {
    if (fs.existsSync(f)) h.update(fs.readFileSync(f));
  }
  return h.digest('hex');
}

function setupPython() {
  if (!fs.existsSync(VENV_PY)) {
    const py = findPython();
    step(`Creating a private Python environment (Python ${py.v.join('.')})`);
    const r = run(py.cmd, [...py.preArgs, '-m', 'venv', VENV]);
    if (r.status !== 0 || !fs.existsSync(VENV_PY)) {
      fail('Could not create the Python environment.' +
        (process.platform === 'linux' ? '\n  On Ubuntu or Debian, first run: sudo apt install python3-venv' : ''));
    }
  }

  step('Installing the analysis packages (the first time this takes a few minutes)');
  run(VENV_PY, ['-m', 'pip', 'install', '--quiet', '--upgrade', 'pip']);
  let r = run(VENV_PY, ['-m', 'pip', 'install', '--quiet', '-r', PY_REQS]);
  if (r.status !== 0) {
    // cvxopt is the only package that sometimes fails to install. Without it the
    // app still works and reports that it used its fallback EDA decomposition.
    say('\n  Retrying without cvxopt…');
    const reqs = fs.readFileSync(PY_REQS, 'utf8').split('\n')
      .filter(l => !/^\s*cvxopt/i.test(l)).join('\n');
    const tmp = path.join(VENV, 'requirements-no-cvxopt.txt');
    fs.writeFileSync(tmp, reqs);
    r = run(VENV_PY, ['-m', 'pip', 'install', '--quiet', '-r', tmp]);
    if (r.status !== 0) {
      fail('Installing the Python packages failed. Check your internet connection and try again.');
    }
    say('  ⚠ cvxopt could not be installed. EDA will use the simpler high-pass decomposition,\n' +
        '    and the app will say so in its notes.');
  }
}

// ── Node packages ───────────────────────────────────────────────────────────
function setupNode() {
  step('Installing the web app packages');
  const npm = IS_WIN ? 'npm.cmd' : 'npm';
  const r = run(npm, ['ci', '--omit=dev', '--no-audit', '--no-fund', '--loglevel=error'], { shell: true });
  if (r.status !== 0) fail('Installing the web app packages failed. Check your internet connection and try again.');
}

// ── AI features ─────────────────────────────────────────────────────────────
// Mirrors server.js: the LLM is on only with an API key and without LLM_DISABLED=1
// Read .env the same way the server does (lib/llm.js decides what is on)
function llmConfig() {
  const env = { ...process.env };
  const envFile = path.join(ROOT, '.env');
  if (fs.existsSync(envFile)) {
    for (const line of fs.readFileSync(envFile, 'utf8').split(/\r?\n/)) {
      const m = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$/);
      if (m && !(m[1] in process.env)) env[m[1]] = m[2].replace(/^["']|["']$/g, '');
    }
  }
  return require(path.join(ROOT, 'lib', 'llm.js')).getConfig(env);
}

// ── Start ───────────────────────────────────────────────────────────────────
function portFree(port) {
  return new Promise(resolve => {
    const srv = net.createServer().once('error', () => resolve(false))
      .once('listening', () => srv.close(() => resolve(true)));
    srv.listen(port, '127.0.0.1');
  });
}

async function freePort(start) {
  for (let p = start; p < start + 20; p++) {
    if (await portFree(p)) return p;
  }
  fail(`Ports ${start}–${start + 19} are all in use. Close other programs and try again.`);
}

function waitForServer(url, timeoutMs = 60000) {
  const t0 = Date.now();
  return new Promise((resolve, reject) => {
    const attempt = () => {
      http.get(url, res => { res.resume(); resolve(); })
        .on('error', () => (Date.now() - t0 > timeoutMs ? reject(new Error('timeout')) : setTimeout(attempt, 500)));
    };
    attempt();
  });
}

async function main() {
  say('Affective Lab');
  say('=============');

  const fp = fingerprint();
  const installed = fs.existsSync(STAMP) && fs.readFileSync(STAMP, 'utf8').trim() === fp
    && fs.existsSync(path.join(ROOT, 'node_modules')) && fs.existsSync(VENV_PY);
  if (!installed) {
    setupPython();
    setupNode();
    fs.writeFileSync(STAMP, fp + '\n');
    say('\n✔ Setup finished. Next time Affective Lab starts straight away.');
  }

  const port = await freePort(FIRST_PORT);
  const url = `http://localhost:${port}`;
  step('Starting Affective Lab');
  const server = spawn(process.execPath, [path.join(ROOT, 'server.js')], {
    cwd: ROOT,
    stdio: 'inherit',
    env: { ...process.env, PYTHON: VENV_PY, HOST: '127.0.0.1', PORT: String(port),
           // behind a proxy (e.g. a university network) let the optional AI calls use it
           ...(process.env.HTTPS_PROXY || process.env.https_proxy
             ? { NODE_USE_ENV_PROXY: '1', NODE_NO_WARNINGS: '1' } : {}) },
  });
  server.on('exit', code => process.exit(code ?? 0));
  for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => server.kill(sig));

  try {
    await waitForServer(url);
  } catch (_) {
    server.kill();
    fail('Affective Lab did not start. The messages above may say why.');
  }
  say('');
  say(`✔ Affective Lab is running at ${url}`);
  const ai = llmConfig();
  if (ai.enabled) {
    say(`  AI features are ON (${ai.model} via ${ai.providerName}): column names, the first 5`);
    say('  rows of each file and the computed results are sent to that service.');
    say('  To keep everything on this computer, open "AI settings" in the app and choose Off.');
  } else {
    say('  Your files stay on this computer (AI features are off).');
    say('  Optional: to get AI column suggestions and the assistant, click "AI off" at the');
    say('  top right of the app and add an OpenRouter or Anthropic key. You can skip this.');
  }
  say('  Keep this window open while you use it. Close it (or press Ctrl+C) to stop.');
  openUrl(url);
}

main();
