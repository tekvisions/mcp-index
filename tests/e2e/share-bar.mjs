/**
 * Server-page share bar, VS Code tab and one-click installs (all built by site.js), Chromium + WebKit, 390 and 1280.
 *
 *   node tests/e2e/share-bar.mjs <built-site-dir>
 *   LIVE_BASE=https://getmcpindex.com node tests/e2e/share-bar.mjs      (runs on production)
 *
 * Every share network opens its own site with this page's URL, Copy link reaches the clipboard and says so,
 * email says it is opening the mail app, native Share appears only where navigator.share exists and is called,
 * the VS Code tab shows `code --add-mcp`, and both one-click buttons open Cursor / VS Code install URLs.
 */
import {createServer} from 'node:http';
import {readFileSync, existsSync, statSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {chromium, webkit} from 'playwright';

const SITE = process.argv[2];
const LIVE = (process.env.LIVE_BASE || '').replace(/\/$/, '');
const PATH = process.env.SHARE_PATH || '/s/io-github-microsoft-playwright-mcp';
const TYPES = {html: 'text/html', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml', woff2: 'font/woff2', json: 'application/json'};
let server = null, BASE = LIVE;
if (!LIVE) {
  server = await new Promise((ok) => { const s = createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname); if (p.endsWith('/')) p += 'index.html';
    let f = normalize(join(SITE, p)); if (existsSync(f) && statSync(f).isDirectory()) f = join(f, 'index.html');
    if (!f.startsWith(normalize(SITE)) || !existsSync(f) || statSync(f).isDirectory()) { res.writeHead(404); return res.end('missing'); }
    res.writeHead(200, {'content-type': TYPES[extname(f).slice(1)] || 'application/octet-stream'}); res.end(readFileSync(f));
  }); s.listen(0, '127.0.0.1', () => ok(s)); });
  BASE = `http://127.0.0.1:${server.address().port}`;
}
const HOSTS = {x: 'x.com', linkedin: 'www.linkedin.com', reddit: 'www.reddit.com', hn: 'news.ycombinator.com', facebook: 'www.facebook.com'};
const fails = []; let clicks = 0;
const external = (u) => !u.startsWith(BASE);
for (const [bname, bt] of [['chromium', chromium], ['webkit', webkit]]) {
  const browser = await bt.launch();
  for (const w of [390, 1280]) {
    const at = `${bname} ${w}`;
    const ctx = await browser.newContext({viewport: {width: w, height: 900}, ...(bname === 'chromium' ? {permissions: ['clipboard-read', 'clipboard-write']} : {})});
    await ctx.route((u) => external(u.href), (r) => r.fulfill({status: 200, contentType: 'text/html', body: 'stub'}));
    await ctx.addInitScript(() => { window.__shared = []; if (location.search.includes('native')) navigator.share = (d) => { window.__shared.push(d); return Promise.resolve(); }; });
    const page = await ctx.newPage();
    const errs = []; page.on('pageerror', (e) => errs.push(String(e)));
    await page.goto(BASE + PATH, {waitUntil: 'load'});
    const bar = page.locator('.share-bar');
    if ((await bar.count()) !== 1) { fails.push(`${at}: share bar count ${await bar.count()}`); await ctx.close(); continue; }
    const order = await page.evaluate(() => { const b = document.querySelector('.share-bar'), f = document.getElementById('faq'), m = document.querySelector('.d-meta');
      return [!f || !!(f.compareDocumentPosition(b) & 4), !!(b.compareDocumentPosition(m) & 4)]; });
    if (!order[0] || !order[1]) fails.push(`${at}: share bar not between Questions and the dates`);
    if (await page.locator('[data-share="native"]').isVisible()) fails.push(`${at}: native Share shown without navigator.share`);
    await bar.scrollIntoViewIfNeeded();
    for (const [k, host] of Object.entries(HOSTS)) {
      const b = page.locator(`[data-share="${k}"]`); const box = await b.boundingBox();
      if (!box || box.width < 44 || box.height < 44) fails.push(`${at}: ${k} target ${box && `${box.width}x${box.height}`}`);
      const [pop] = await Promise.all([ctx.waitForEvent('page', {timeout: 5000}), b.click()]); clicks++;
      const u = pop.url(); if (new URL(u).host !== host || !decodeURIComponent(u).includes(PATH)) fails.push(`${at}: ${k} opened ${u}`); await pop.close();
    }
    await page.locator('[data-share="copy"]').click(); clicks++;
    if ((await page.locator('.shr-toast').innerText()) !== 'Link copied') fails.push(`${at}: no "Link copied"`);
    if (bname === 'chromium' && !(await page.evaluate(() => navigator.clipboard.readText())).includes(PATH)) fails.push(`${at}: clipboard lacks the page URL`);
    await page.locator('[data-share="email"]').click(); clicks++;
    if (!(await page.locator('.shr-toast').innerText()).includes('email')) fails.push(`${at}: email did nothing visible`);
    const rep = await page.locator('.share-bar a[data-report]').getAttribute('href');
    if (!rep.startsWith('mailto:contact@kymatalabs.com') || !decodeURIComponent(rep).includes(PATH)) fails.push(`${at}: report link ${rep}`);
    const vt = page.locator('.quick-install .qtab', {hasText: 'VS Code'});
    if (!(await vt.isVisible())) fails.push(`${at}: no VS Code tab`);
    else { await vt.click(); clicks++; const t = await page.locator('.quick-install .qpanel.on').innerText(); if (!t.includes('code --add-mcp')) fails.push(`${at}: VS Code panel shows ${t.slice(0, 60)}`); }
    for (const [k, host] of [['cursor', 'cursor.com'], ['vscode', 'insiders.vscode.dev']]) {
      const a = page.locator(`.oneclick [data-oneclick="${k}"]`);
      if (!(await a.isVisible())) { fails.push(`${at}: one-click ${k} not visible`); continue; }
      const [pop] = await Promise.all([ctx.waitForEvent('page', {timeout: 5000}), a.click()]); clicks++;
      if (new URL(pop.url()).host !== host) fails.push(`${at}: ${k} opened ${pop.url()}`); await pop.close();
    }
    await page.goto(BASE + PATH + '?native=1', {waitUntil: 'load'});
    const n = page.locator('[data-share="native"]');
    if (!(await n.isVisible())) fails.push(`${at}: native Share hidden although supported`);
    else { await n.click(); clicks++; const s = await page.evaluate(() => window.__shared); if (!s.length || !s[0].url.includes(PATH)) fails.push(`${at}: navigator.share not called with the page URL`); }
    if (errs.length) fails.push(`${at}: page errors ${errs}`);
    await ctx.close();
  }
  await browser.close();
}
if (server) server.close();
console.log(`share-bar: ${clicks} clicks, ${fails.length} failures`);
for (const f of fails) console.log('  FAIL ' + f);
process.exit(fails.length ? 1 : 0);
