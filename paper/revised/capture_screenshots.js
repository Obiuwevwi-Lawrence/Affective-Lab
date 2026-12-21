#!/usr/bin/env node
// Recapture the paper's three app screenshots (Fig. 1 and Fig. 3).
//
// 1. Build the study files from your WESAD E4 copy:
//      python3 study/prepare_study_files.py "<folder with S*_E4_Data>"
// 2. Start the app:   PORT=3055 HOST=127.0.0.1 node server.js
// 3. Run:             node paper/revised/capture_screenshots.js [http://localhost:3055]
//
// With --assistant it saves the AI-assistant figure (Fig. 4) instead. Start
// the app with an AI key first (AI settings in the app, or .env), then run
//      node paper/revised/capture_screenshots.js --assistant [url]
// The replies come from the live model, so they differ from run to run.
//
// With --protocol it instead saves the reference screens for the usability
// study protocol (Tasks 2, 3, 6 and 7, Appendix G) to study/files/screens/.
//
// Needs Playwright (npm i -g playwright).
const path = require('path');
const { chromium } = require('playwright');

const args = process.argv.slice(2);
const PROTOCOL = args.includes('--protocol');
const ASSISTANT = args.includes('--assistant');
const QUESTIONS = [
  'Summarise the key findings.',
  'Was this person stressed during the recording?',
];
const URL = args.find(a => a.startsWith('http')) || 'http://localhost:3055';
const FILES = path.join(__dirname, '..', '..', 'study', 'files');
const OUT = PROTOCOL ? path.join(FILES, 'screens') : path.join(__dirname, 'figures');

async function run(browser, { file, analyses, plots, width, height, out, crop }) {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
  await page.goto(URL);
  await page.setInputFiles('#finput', path.join(FILES, file));
  await page.waitForSelector('.cmrow select');
  for (const a of analyses) await page.click(`.aitem:has-text("${a}")`);
  await page.click('#runBtn');
  await page.waitForSelector('#ptlist input', { state: 'attached', timeout: 180000 });
  for (const p of plots) await page.check(`#ptlist input[data-pid="${p}"]`);
  await page.click('#plotBtn');
  await page.waitForTimeout(3000);
  // Put the validity notes at the top of the results panel.
  await page.evaluate(() => {
    const m = document.getElementById('main');
    const n = document.querySelector('.notice');
    m.scrollTop += n.getBoundingClientRect().top - m.getBoundingClientRect().top - 12;
    document.querySelector('.sidebar').scrollTop = 0;
  });
  await page.waitForTimeout(500);
  if (crop) {
    // Results panel only: from the notes to the bottom of the first plot.
    const box = await page.evaluate(() => {
      const m = document.getElementById('main').getBoundingClientRect();
      const n = document.querySelector('.notice').getBoundingClientRect();
      const plots = [...document.querySelectorAll('#main .pcard, #main .plot-card, #main canvas')];
      const bottom = Math.max(...plots.map(e => e.closest('div').getBoundingClientRect().bottom));
      return { x: m.left, y: n.top - 6, width: m.width, height: Math.min(bottom, m.bottom) - n.top + 18 };
    });
    await page.screenshot({ path: path.join(OUT, out), clip: box });
  } else {
    await page.screenshot({ path: path.join(OUT, out) });
  }
  await page.close();
}

async function assistant(browser) {
  const page = await browser.newPage({ viewport: { width: 1600, height: 2600 }, deviceScaleFactor: 2 });
  await page.goto(URL);
  await page.setInputFiles('#finput', path.join(FILES, 'EDA_HR_A.csv'));
  await page.waitForSelector('.cmrow select');
  for (const a of ['EDA / GSR', 'Heart Rate']) await page.click(`.aitem:has-text("${a}")`);
  await page.click('#runBtn');
  await page.waitForSelector('#ptlist input', { state: 'attached', timeout: 180000 });
  await page.waitForSelector('#cinput:not([disabled])');
  await page.click('#chatExpand');
  for (const q of QUESTIONS) {
    const before = await page.locator('#cmsgs .cm.a').count();
    await page.fill('#cinput', q);
    await page.click('#csend');
    // Wait for the reply to replace the "…" placeholder
    await page.waitForFunction(n => {
      const a = document.querySelectorAll('#cmsgs .cm.a');
      return a.length === n + 1 && a[a.length - 1].textContent.trim() !== '…';
    }, before, { timeout: 180000 });
  }
  const text = await page.evaluate(() => [...document.querySelectorAll('#cmsgs .cm')].map(e => e.className + ': ' + e.innerText).join('\n\n'));
  require('fs').writeFileSync(path.join(OUT, 'app_assistant.txt'), text + '\n');
  // The figure shows the last exchange only; the full transcript is in app_assistant.txt
  await page.evaluate(() => {
    const msgs = [...document.querySelectorAll('#cmsgs .cm')];
    const lastQ = msgs.map(e => e.classList.contains('u')).lastIndexOf(true);
    msgs.forEach((e, i) => { if (!e.classList.contains('s') && i < lastQ) e.remove(); });
    const c = document.getElementById('cmsgs');
    c.style.overflow = 'visible'; c.style.maxHeight = 'none';
  });
  await page.waitForTimeout(500);
  const box = await page.evaluate(() => {
    const p = document.getElementById('chatPanel').getBoundingClientRect();
    const last = [...document.querySelectorAll('#cmsgs .cm')].pop().getBoundingClientRect();
    return { x: p.left + 5, y: p.top, width: p.width - 5, height: Math.min(last.bottom + 12, p.bottom) - p.top };
  });
  await page.screenshot({ path: path.join(OUT, 'app_assistant.png'), clip: box });
  await page.close();
}

(async () => {
  const browser = await chromium.launch();
  if (ASSISTANT) {
    await assistant(browser);
    await browser.close();
    console.log('Saved', path.join(OUT, 'app_assistant.png'));
    return;
  }
  if (PROTOCOL) {
    require('fs').mkdirSync(OUT, { recursive: true });
    const panel = { width: 1150, height: 1100, crop: true };
    await run(browser, { ...panel, file: 'EDA_A.csv', analyses: ['EDA / GSR'], plots: ['eda_decomp'], out: 'task2_eda.png' });
    await run(browser, { ...panel, file: 'IBI_A.csv', analyses: ['Heart Rate'], plots: ['hr_poincare'], out: 'task3_hrv.png' });
    await run(browser, { ...panel, file: 'EDA_lowrate.csv', analyses: ['EDA / GSR'], plots: ['eda_scl'], out: 'task6_lowrate.png' });
    await run(browser, { ...panel, file: 'HR_only.csv', analyses: ['Heart Rate'], plots: ['hr_raw'], out: 'task7_hr_only.png' });
    await browser.close();
    console.log('Saved to', OUT);
    return;
  }
  await run(browser, { file: 'EDA_HR_A.csv', analyses: ['EDA / GSR', 'Heart Rate'],
    plots: ['eda_decomp', 'hr_raw'], width: 1600, height: 1050, out: 'app_interface.png' });
  await run(browser, { file: 'IBI_A.csv', analyses: ['Heart Rate'], plots: ['hr_poincare'],
    width: 1150, height: 1100, out: 'app_hrv_ibi.png', crop: true });
  await run(browser, { file: 'EDA_lowrate.csv', analyses: ['EDA / GSR'], plots: ['eda_scl'],
    width: 1150, height: 1100, out: 'app_eda_lowrate.png', crop: true });
  await browser.close();
  console.log('Saved to', OUT);
})();
