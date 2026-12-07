/**
 * Web-font swap must not shift the layout. Chromium, mobile profile (412x823, 4x
 * slower-than-real is not needed: fonts are held back 1.2s so the swap lands after
 * first paint, the worst case Lighthouse sees on slow 4G).
 *
 *   node tests/e2e/cls-fonts.mjs <built-site-dir>
 *   LIVE_BASE=https://getmcpindex.com node tests/e2e/cls-fonts.mjs
 *
 * Budget: CLS < 0.05 on / and on the two other page types that lead with the same
 * serif headline, in both themes, with and without the fonts delayed.
 */
import {createServer} from 'node:http';
import {readFileSync, existsSync, statSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {chromium} from 'playwright';

const SITE = process.argv[2];
const LIVE = process.env.LIVE_BASE || '';
const BUDGET = Number(process.env.CLS_BUDGET || 0.05);
const TYPES = {html: 'text/html', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml', woff2: 'font/woff2', json: 'application/json', txt: 'text/plain', xml: 'application/xml'};
let server = null, BASE = LIVE.replace(/\/$/, '');
if (!LIVE) {
  server = await new Promise((ok) => { const s = createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname); if (p.endsWith('/')) p += 'index.html';
    const f = normalize(join(SITE, p));
    if (!f.startsWith(normalize(SITE)) || !existsSync(f) || statSync(f).isDirectory()) { res.writeHead(404); return res.end('missing'); }
    res.writeHead(200, {'content-type': TYPES[extname(f).slice(1)] || 'application/octet-stream'}); res.end(readFileSync(f));
  }); s.listen(0, '127.0.0.1', () => ok(s)); });
  BASE = `http://127.0.0.1:${server.address().port}`;
}

const browser = await chromium.launch();
const failures = [];
const rows = [];
for (const path of ['/', '/best-mcp-servers/', '/about/']) {
  for (const theme of ['dark', 'light']) {
    for (const delay of [0, 1200]) {
      const ctx = await browser.newContext({viewport: {width: 412, height: 823}, deviceScaleFactor: 1.75, isMobile: true, hasTouch: true, colorScheme: theme});
      const page = await ctx.newPage();
      if (delay) await page.route('**/*.woff2', async (route) => { await new Promise((r) => setTimeout(r, delay)); await route.continue(); });
      await page.addInitScript(() => {
        window.__cls = 0; window.__shifts = [];
        new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) {
          window.__cls += e.value;
          window.__shifts.push({v: e.value, n: (e.sources || []).map((s) => (s.node && (s.node.id ? '#' + s.node.id : s.node.nodeName + '.' + (s.node.className || ''))) || '?').join(',')});
        } }).observe({type: 'layout-shift', buffered: true});
      });
      await page.goto(BASE + path, {waitUntil: 'load'});
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(delay ? 2200 : 600);
      const {cls, shifts} = await page.evaluate(() => ({cls: window.__cls, shifts: window.__shifts}));
      rows.push(`${path} ${theme} fontDelay=${delay}ms CLS=${cls.toFixed(4)} ${cls >= BUDGET ? JSON.stringify(shifts) : ''}`);
      if (cls >= BUDGET) failures.push(`${path} ${theme} delay=${delay}: CLS ${cls.toFixed(4)} >= ${BUDGET} ${JSON.stringify(shifts)}`);
      await ctx.close();
    }
  }
}
await browser.close();
if (server) server.close();
console.log(rows.join('\n'));
if (failures.length) { console.error('\nFAIL\n' + failures.join('\n')); process.exit(1); }
console.log(`\nPASS: ${rows.length} runs, CLS < ${BUDGET}`);
