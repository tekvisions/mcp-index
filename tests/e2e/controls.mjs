/**
 * Control behaviour on the built site, Chromium + WebKit, 390 and 1280, both themes:
 * theme switch (state, aria-pressed, persists on reload), mobile menu (aria-expanded,
 * opens, Escape closes and returns focus), install tabs (click and arrow keys),
 * copy buttons (confirm), category disclosure, and hover feedback on links and chips.
 *
 * Usage: node tests/e2e/controls.mjs <built-site-dir>
 */
import {createServer} from 'node:http';
import {readFileSync, existsSync, statSync, readdirSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {chromium, webkit} from 'playwright';

const SITE = process.argv[2];
const TYPES = {html: 'text/html', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml', woff2: 'font/woff2', json: 'application/json'};
const server = await new Promise((ok) => { const s = createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname); if (p.endsWith('/')) p += 'index.html';
  const f = normalize(join(SITE, p));
  if (!f.startsWith(normalize(SITE)) || !existsSync(f) || statSync(f).isDirectory()) { res.writeHead(404); return res.end('missing'); }
  res.writeHead(200, {'content-type': TYPES[extname(f).slice(1)] || 'application/octet-stream'}); res.end(readFileSync(f));
}); s.listen(0, '127.0.0.1', () => ok(s)); });
const BASE = `http://127.0.0.1:${server.address().port}`;
const detail = existsSync(join(SITE, 's')) ? readdirSync(join(SITE, 's')).find((d) => existsSync(join(SITE, 's', d, 'index.html'))) : null;
const failures = [];

for (const [name, launcher] of [['chromium', chromium], ['webkit', webkit]]) {
  const browser = await launcher.launch();
  for (const [w, h] of [[390, 844], [1280, 800]]) for (const theme of ['dark', 'light']) {
    const ctx = await browser.newContext({viewport: {width: w, height: h}, colorScheme: theme, ...(name === 'chromium' ? {permissions: ['clipboard-read', 'clipboard-write']} : {})});
    await ctx.addInitScript((t) => { if (!sessionStorage.getItem('seeded')) { localStorage.setItem('theme', t); sessionStorage.setItem('seeded', '1'); } }, theme);
    const page = await ctx.newPage();
    const at = `${name} ${w} ${theme}`;
    const fail = (m) => failures.push(`${at}: ${m}`);

    await page.goto(BASE + '/', {waitUntil: 'load'});
    // theme switch
    const other = theme === 'dark' ? 'light' : 'dark';
    await page.click(`[data-theme-toggle][data-theme-value="${other}"]`);
    if (await page.evaluate(() => document.documentElement.dataset.theme) !== other) fail(`theme switch does not set ${other}`);
    if (await page.getAttribute(`[data-theme-toggle][data-theme-value="${other}"]`, 'aria-pressed') !== 'true') fail('theme switch aria-pressed not updated');
    await page.reload({waitUntil: 'load'});
    if (await page.evaluate(() => document.documentElement.dataset.theme) !== other) fail('theme choice does not survive a reload');
    await page.click(`[data-theme-toggle][data-theme-value="${theme}"]`);

    // hover feedback on a prose link and a chip
    for (const q of ['main p a[href]', 'main .chip[href]']) {
      const el = page.locator(q).first();
      if (!(await el.count()) || !(await el.isVisible())) continue;
      const look = () => el.evaluate((n) => { const c = getComputedStyle(n); return [c.color, c.backgroundColor, c.borderColor, c.textDecorationLine, c.textDecorationColor, c.textDecorationThickness].join('|'); });
      await page.mouse.move(0, 0); const before = await look();
      await el.hover(); await page.waitForTimeout(250); const after = await look();
      if (before === after) fail(`no hover feedback on ${q}`);
    }

    if (w === 390) {
      // menu
      const btn = page.locator('[data-menu]');
      if (await btn.getAttribute('aria-expanded') !== 'false') fail('menu button has no aria-expanded="false" when closed');
      await btn.click();
      if (!(await page.locator('.hd .nav').isVisible())) fail('menu does not open');
      if (await btn.getAttribute('aria-expanded') !== 'true') fail('menu button aria-expanded not "true" when open');
      await page.keyboard.press('Escape');
      if (await page.locator('.hd .nav').isVisible()) fail('Escape does not close the menu');
      else if (!(await btn.evaluate((b) => b === document.activeElement))) fail('focus does not return to the menu button after Escape');
      // category disclosure
      const sm = page.locator('.cat-browse summary');
      if (await sm.count()) { await sm.click(); if (!(await page.locator('.cat-browse .filters').isVisible())) fail('Browse by category does not open'); }
    }

    if (detail) {
      await page.goto(`${BASE}/s/${detail}/`, {waitUntil: 'load'});
      const tabs = page.locator('[role=tablist] [role=tab]');
      if (await tabs.count() > 1) {
        await tabs.nth(1).click();
        const st = await page.evaluate(() => { const t = [...document.querySelectorAll('[role=tablist] [role=tab]')]; const p = (x) => document.getElementById(x.getAttribute('aria-controls')); return t.map((x) => [x.getAttribute('aria-selected'), p(x) && p(x).getBoundingClientRect().height > 0]); });
        if (st[1][0] !== 'true' || !st[1][1] || st[0][1]) fail(`install tab click does not switch panels ${JSON.stringify(st.slice(0, 2))}`);
        await page.keyboard.press('ArrowRight');
        if (await tabs.nth(2).getAttribute('aria-selected') !== 'true') fail('ArrowRight does not move to the next install tab');
      }
    }
    for (const path of [detail && `/s/${detail}/`, '/best-mcp-servers/', '/cursor/', '/guides/add-mcp-server-to-claude-code/'].filter(Boolean)) {
      if (!existsSync(join(SITE, path, 'index.html'))) continue;
      await page.goto(BASE + path, {waitUntil: 'load'});
      const copy = page.locator('button.copy:visible, button.cbtn:visible').first();
      if (!(await copy.count())) { fail(`${path}: no working copy button`); continue; }
      const html0 = await copy.innerHTML(); const before = (await copy.innerText()).trim();
      await copy.click(); await page.waitForTimeout(150);
      if ((await copy.innerText()).trim() === before) fail(`${path}: copy button gives no confirmation ("${before}")`);
      await page.waitForTimeout(1800);
      if ((await copy.innerHTML()) !== html0) fail(`${path}: copy button does not return to its original label and icon`);
    }
    await ctx.close();
  }
  await browser.close();
}
server.close();
for (const f of [...new Set(failures)]) console.log('FAIL', f);
console.log(`${new Set(failures).size} control failures`);
process.exit(failures.length ? 1 : 0);
