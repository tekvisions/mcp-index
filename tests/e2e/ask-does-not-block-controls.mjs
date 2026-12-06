/**
 * Ask AI must not intercept or delay the existing page controls (theme, menu, search, copy).
 * The panel stays closed unless the header entry is clicked. Header controls must not overlap.
 * Failures here are why the existing controls.mjs run can hit the 20-minute CI cap (Playwright
 * waits 30s when another element intercepts a click).
 *
 *   node tests/e2e/ask-does-not-block-controls.mjs <built-site-dir>
 */
import {createRequire} from 'node:module';
import {readFileSync, existsSync, statSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {createServer} from 'node:http';
const pw = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');

const SITE = process.argv[2];
if (!SITE) { console.error('usage: node tests/e2e/ask-does-not-block-controls.mjs <built-site-dir>'); process.exit(2); }
const ENGINES = (process.env.ASK_ENGINES || 'chromium,webkit').split(',');
const TYPES = {html: 'text/html', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml', woff2: 'font/woff2', json: 'application/json', txt: 'text/plain', xml: 'application/xml'};
const server = await new Promise((ok) => { const s = createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname); if (p.endsWith('/')) p += 'index.html';
  const f = normalize(join(SITE, p));
  if (!f.startsWith(normalize(SITE)) || !existsSync(f) || statSync(f).isDirectory()) { res.writeHead(404); return res.end('missing'); }
  res.writeHead(200, {'content-type': TYPES[extname(f).slice(1)] || 'application/octet-stream'}); res.end(readFileSync(f));
}); s.listen(0, '127.0.0.1', () => ok(s)); });
const BASE = `http://127.0.0.1:${server.address().port}`;
const PAGES = ['/', '/best-mcp-servers/', '/guides/', '/ai/', '/about/', '/404.html'].filter((p) => p === '/404.html' || existsSync(join(SITE, p, 'index.html')));
const failures = [];

async function clickFast(page, locator, label, where) {
  const started = Date.now();
  try {
    await locator.click({timeout: 4000, force: false});
  } catch (e) {
    failures.push(`${where}: click on ${label} did not complete in 4s (${String(e.message).split('\n')[0].slice(0, 220)})`);
    return false;
  }
  if (Date.now() - started > 3500) failures.push(`${where}: click on ${label} took ${Date.now() - started}ms (likely intercepted)`);
  return true;
}

for (const engine of ENGINES) {
  const browser = await pw[engine].launch();
  for (const theme of ['dark', 'light']) for (const w of [1280, 390]) {
    const ctx = await browser.newContext({viewport: {width: w, height: w < 500 ? 844 : 800}, colorScheme: theme});
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch {} }, theme);
    const page = await ctx.newPage();
    for (const path of PAGES) {
      const where = `${engine} ${w}px ${theme} ${path}`;
      await page.goto(BASE + path, {waitUntil: 'load'});
      await page.waitForLoadState('networkidle').catch(() => {});
      // Header geometry: no overlap, Ask stays on screen.
      const geom = await page.evaluate(() => {
        const kids = [...document.querySelectorAll('.hd .wrap > *')].filter((e) => e.offsetParent !== null);
        const boxes = kids.map((e) => { const r = e.getBoundingClientRect(); return {n: (e.id || e.className || e.tagName) + '', x: r.x, r: r.right, y: r.y, b: r.bottom}; });
        const ov = [];
        for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
          const a = boxes[i], b = boxes[j];
          if (a.x < b.r - 1 && b.x < a.r - 1 && a.y < b.b - 1 && b.y < a.b - 1) ov.push(a.n + ' overlaps ' + b.n);
        }
        const ask = document.querySelector('#ask')?.getBoundingClientRect();
        return {ov, overflow: document.documentElement.scrollWidth - innerWidth, ask: ask && {x: ask.x, w: ask.width, h: ask.height, y: ask.y}};
      });
      if (geom.ov.length) failures.push(`${where}: header overlap: ${geom.ov.join('; ')}`);
      if (geom.overflow > 1) failures.push(`${where}: page overflows sideways by ${geom.overflow}px`);
      if (!geom.ask || geom.ask.x < 0 || geom.ask.x + geom.ask.w > w + 0.5) failures.push(`${where}: Ask entry is off-screen`);

      const panelOpen = async () => page.evaluate(() => {
        const el = document.getElementById('aip');
        const scrim = document.querySelector('[data-ask-scrim]');
        return !!(el && !el.hidden && el.offsetParent !== null) || !!(scrim && !scrim.hidden && getComputedStyle(scrim).display !== 'none');
      });

      const other = theme === 'dark' ? 'light' : 'dark';
      const tgl = page.locator(`[data-theme-toggle][data-theme-value="${other}"]:visible`).first();
      if (await tgl.count()) {
        await clickFast(page, tgl, `theme ${other}`, where);
        if (await panelOpen()) failures.push(`${where}: Ask panel opened when the theme switch was clicked`);
        await page.locator(`[data-theme-toggle][data-theme-value="${theme}"]:visible`).first().click({timeout: 4000}).catch((e) => failures.push(`${where}: theme restore: ${e.message.split('\n')[0]}`));
        if (await panelOpen()) failures.push(`${where}: Ask panel opened when the theme was restored`);
      } else failures.push(`${where}: theme switch missing`);

      if (w <= 640) {
        const menu = page.locator('[data-menu]:visible').first();
        if (await menu.count()) {
          await clickFast(page, menu, 'menu', where);
          if (await panelOpen()) failures.push(`${where}: Ask panel opened when the menu was clicked`);
          await menu.click({timeout: 4000}).catch(() => {});
        }
      }

      const copy = page.locator('[data-copy] button.copy, [data-copy].copy, button.copy').first();
      if (await copy.count() && await copy.isVisible()) {
        await clickFast(page, copy, 'copy', where);
        if (await panelOpen()) failures.push(`${where}: Ask panel opened when a copy button was clicked`);
      }

      await page.keyboard.press('Control+k');
      await page.waitForTimeout(200);
      if (await panelOpen()) failures.push(`${where}: Ask panel opened on Ctrl+K (that shortcut is search, not Ask AI)`);
    }
    await page.close();
    await ctx.close();
  }
  await browser.close();
}
server.close();
for (const f of [...new Set(failures)]) console.log('FAIL', f);
console.log(`${new Set(failures).size} ask-vs-controls failures`);
process.exit(failures.length ? 1 : 0);
