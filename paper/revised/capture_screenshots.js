#!/usr/bin/env node
// Recapture the paper's three app screenshots (Fig. 1 and Fig. 3).
//
// 1. Build the study files from your WESAD E4 copy:
//      python3 study/prepare_study_files.py "<folder with S*_E4_Data>"
// 2. Start the app:   PORT=3055 HOST=127.0.0.1 node server.js
// 3. Run:             node paper/revised/capture_screenshots.js [http://localhost:3055]
//
// With --protocol it instead saves the reference screens for the usability
// study protocol (Tasks 2, 3, 6 and 7, Appendix G) to study/files/screens/.
//
// Needs Playwright (npm i -g playwright).
const path = require('path');
const { chromium } = require('playwright');

const args = process.argv.slice(2);
const PROTOCOL = args.includes('--protocol');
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

(async () => {
  const browser = await chromium.launch();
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
