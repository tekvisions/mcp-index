/**
 * Ask AI on every page: header entry, modal panel (right drawer at 1280, bottom sheet at 390), a real answer,
 * Esc / Back / Ctrl+/ / focus return, New chat, and engagement pings that never carry question text.
 * Chromium + WebKit, 390 and 1280, dark and light.
 *
 *   node tests/e2e/ask-ai-panel.mjs <built-site-dir>      (serves the build locally; /api/ask is stubbed)
 *   LIVE_BASE=https://getmcpindex.com node tests/e2e/ask-ai-panel.mjs   (production: needs a real GLM answer, source "fireworks")
 */
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {readFileSync, existsSync, statSync, readdirSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
const pw = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');

const SITE = process.argv[2];
const LIVE = (process.env.LIVE_BASE || '').replace(/\/$/, '');
const ENGINES = (process.env.ASK_ENGINES || 'chromium,webkit').split(',');
const TYPES = {html: 'text/html', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml', woff2: 'font/woff2', json: 'application/json', txt: 'text/plain', xml: 'application/xml'};
let server = null, BASE = LIVE;
if (!LIVE) {
  server = await new Promise((ok) => { const s = createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname); if (p.endsWith('/')) p += 'index.html';
    const f = normalize(join(SITE, p));
    if (!f.startsWith(normalize(SITE)) || !existsSync(f) || statSync(f).isDirectory()) { res.writeHead(404); return res.end('missing'); }
    res.writeHead(200, {'content-type': TYPES[extname(f).slice(1)] || 'application/octet-stream'}); res.end(readFileSync(f));
  }); s.listen(0, '127.0.0.1', () => ok(s)); });
  BASE = `http://127.0.0.1:${server.address().port}`;
}
const detail = !LIVE && existsSync(join(SITE, 's')) ? readdirSync(join(SITE, 's')).filter((d) => existsSync(join(SITE, 's', d, 'index.html')))[0] : null;
const PAGES = ['/', '/catalog/2/', '/best-mcp-servers/', '/categories/', '/servers/postgres/', '/stats/', '/guides/', '/guides/mcp-config-json/', '/ai/', '/about/', '/privacy/', '/404.html', ...(detail ? [`/s/${detail}/`] : [])]
  .filter((p) => LIVE || p === '/404.html' || existsSync(join(SITE, p, 'index.html')));
const QUESTION = 'zz-private-phrase: which server helps with github issues?';
const failures = [];
let loads = 0, answers = 0;

async function pageChecks(ctx, engine, w, theme, path) {
  const where = `${engine} ${w}px ${theme} ${path}`;
  const fail = (m) => failures.push(`${where}: ${m}`);
  const page = await ctx.newPage();
  const pings = [], questions = [];
  await page.route('**/api/ask', async (route) => {
    const req = route.request();
    let body = {}; try { body = JSON.parse(req.postData() || '{}'); } catch {}
    if (body.event) pings.push(body.event); else questions.push(body.q);
    if (LIVE || body.event) return route.continue();
    return route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify({source: 'fireworks', model: 'stub', answer: 'Use the GitHub MCP server for issues and pull requests.', picks: [{slug: 'github', title: 'GitHub', category: 'Dev', npm_weekly: 1234}], disclaimer: ''})});
  });
  await page.goto(BASE + path, {waitUntil: 'load'}); loads++;
  await page.waitForLoadState('networkidle').catch(() => {});
  const btn = page.locator('#ask[data-ask-open="header"]');
  if ((await btn.count()) !== 1) { fail('header Ask AI entry missing'); await page.close(); return; }
  const bb = await btn.boundingBox();
  if (!bb || bb.width < 43.5 || bb.height < 43.5) fail(`header entry is ${bb && Math.round(bb.width)}x${bb && Math.round(bb.height)}, under 44px`);
  if (bb && (bb.x < 0 || bb.x + bb.width > w + 0.5)) fail('header entry is off-screen');
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (overflow > 1) fail(`page scrolls sideways by ${overflow}px with the entry in the header`);
  // The header's controls must not overlap each other.
  const boxes = await page.evaluate(() => [...document.querySelectorAll('.hd .wrap > *')].filter((e) => e.offsetParent !== null).map((e) => { const r = e.getBoundingClientRect(); return {n: (e.id || e.className || e.tagName) + '', x: r.x, r: r.right, y: r.y, b: r.bottom}; }));
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i], b = boxes[j];
    if (a.x < b.r - 1 && b.x < a.r - 1 && a.y < b.b - 1 && b.y < a.b - 1) fail(`header controls overlap: ${a.n} and ${b.n}`);
  }
  await btn.click();
  const dlg = page.locator('#aip[role="dialog"]');
  await dlg.waitFor({state: 'visible', timeout: 4000}).catch(() => fail('panel did not open'));
  if (!(await dlg.isVisible())) { await page.close(); return; }
  if ((await dlg.getAttribute('aria-modal')) !== 'true') fail('panel is not aria-modal');
  if ((await btn.getAttribute('aria-expanded')) !== 'true') fail('entry aria-expanded is not true while open');
  if (!(await page.locator('[data-ask-scrim]').isVisible())) fail('no scrim while open');
  await page.waitForTimeout(350); // let the slide-in finish before measuring
  const g = await dlg.boundingBox(), vh = page.viewportSize().height;
  if (w >= 700) {
    if (Math.abs(g.x + g.width - w) > 1.5 || g.width > 500 || g.width < 320) fail(`desktop panel should be a right drawer <=500px wide, got x=${Math.round(g.x)} w=${Math.round(g.width)}`);
    if (g.height < vh - 2) fail(`desktop drawer should be full height, got ${Math.round(g.height)} of ${vh}`);
  } else {
    if (g.width < w - 1 || g.x > 1) fail(`phone sheet should be full width, got w=${Math.round(g.width)}`);
    if (g.y > 24 || g.y + g.height < vh - 1) fail(`phone sheet should reach the bottom and stay near full height, got y=${Math.round(g.y)} h=${Math.round(g.height)}`);
    if (!(await page.locator('.aip-grab').isVisible())) fail('phone sheet has no grabber');
  }
  const focused = await page.evaluate(() => document.activeElement && document.activeElement.id);
  if (focused !== 'aip-q') fail(`focus should move into the composer, is on ${focused}`);
  const contrast = await page.evaluate(() => {
    const lum = (c) => { const m = c.match(/[\d.]+/g).map(Number); return [m[0], m[1], m[2]].map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0); };
    const el = document.querySelector('#aip-t'), bg = getComputedStyle(document.querySelector('#aip')).backgroundColor;
    const a = lum(getComputedStyle(el).color), b = lum(bg);
    return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
  });
  if (contrast < 4.5) fail(`panel title contrast ${contrast.toFixed(2)} < 4.5`);
  // Esc closes and returns focus.
  await page.keyboard.press('Escape');
  if (await dlg.isVisible()) fail('Esc did not close the panel');
  if ((await page.evaluate(() => document.activeElement && document.activeElement.id)) !== 'ask') fail('focus did not return to the header entry after Esc');
  if (await page.evaluate(() => document.documentElement.classList.contains('aip-lock'))) fail('page stays scroll-locked after close');
  // Ctrl+/ toggles, Back closes.
  await page.keyboard.press('Control+/');
  if (!(await dlg.isVisible())) fail('Ctrl+/ did not open the panel');
  await page.goBack().catch(() => {});
  await page.waitForTimeout(150);
  if (await dlg.isVisible()) fail('Back did not close the panel');
  if (page.url() !== BASE + path) fail(`Back left the page: ${page.url()}`);
  // A real question and answer, then New chat (home and one detail page, every combination).
  if (path === '/' || path.startsWith('/s/')) {
    await btn.click(); await dlg.waitFor({state: 'visible'});
    await page.fill('#aip-q', QUESTION);
    await page.keyboard.press('Enter');
    const ans = page.locator('#aip .aip-bot:not(.aip-pend):not(.aip-err)');
    await ans.first().waitFor({state: 'visible', timeout: LIVE ? 30000 : 5000}).catch(() => fail('no answer appeared'));
    const text = (await ans.first().innerText().catch(() => '')).trim();
    if (text.length < 20) fail(`answer too short: "${text}"`); else answers++;
    if (LIVE && /no AI summary right now/.test(text)) fail('live answer came from the catalog fallback, not the model');
    if (!(await page.locator('#aip .aip-pick').count())) fail('answer has no server cards');
    if (!(await page.locator('[data-ask-new]').isVisible())) fail('New chat is not offered after the first answer');
    await page.locator('[data-ask-new]').click();
    if ((await page.locator('#aip .aip-msg').count()) !== 0) fail('New chat did not clear the conversation');
    if (!(await page.locator('#aip .aip-chip').first().isVisible())) fail('suggestions did not return after New chat');
    await page.keyboard.press('Escape');
    for (const ev of ['open', 'new_chat']) if (!pings.includes(ev)) fail(`engagement ping "${ev}" not sent`);
    if (questions.length !== 1) fail(`expected one question request, saw ${questions.length}`);
  }
  await page.close();
}

for (const engine of ENGINES) {
  const browser = await pw[engine].launch();
  for (const theme of ['dark', 'light']) for (const w of [1280, 390]) {
    const ctx = await browser.newContext({viewport: {width: w, height: w < 500 ? 844 : 800}, colorScheme: theme});
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch {} }, theme);
    for (const path of PAGES) {
      try { await pageChecks(ctx, engine, w, theme, path); }
      catch (e) { failures.push(`${engine} ${w}px ${theme} ${path}: crashed ${String(e.message).split('\n')[0].slice(0, 200)}`); }
    }
    await ctx.close();
  }
  await browser.close();
}
if (server) server.close();
for (const f of [...new Set(failures)]) console.log('FAIL', f);
console.log(`${new Set(failures).size} Ask AI failures · ${loads} page loads, ${answers} answers`);
process.exit(failures.length ? 1 : 0);
