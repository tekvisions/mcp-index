/**
 * axe-core on every page type, Chromium + WebKit, 390 and 1280, both themes. Zero violations required.
 *
 *   node tests/e2e/axe.mjs <built-site-dir>
 *   LIVE_BASE=https://getmcpindex.com node tests/e2e/axe.mjs
 */
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {readFileSync, existsSync, statSync, readdirSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {chromium, webkit} from 'playwright';

const require = createRequire(import.meta.url);
const AXE = readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const SITE = process.argv[2], LIVE = (process.env.LIVE_BASE || '').replace(/\/$/, '');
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
const detail = LIVE
  ? [...new Set([...(await (await fetch(BASE + '/best-mcp-servers/')).text()).matchAll(/href="\/s\/([a-z0-9-]+)\/?"/g)].map((m) => m[1]))].slice(0, 2)
  : (existsSync(join(SITE, 's')) ? readdirSync(join(SITE, 's')).filter((d) => existsSync(join(SITE, 's', d, 'index.html'))).slice(0, 2) : []);
const PATHS = ['/', '/catalog/2/', '/best-mcp-servers/', '/categories/', '/category/databases/', '/servers/', '/servers/postgres/', '/remote/', '/stats/', '/guides/',
  '/guides/add-mcp-server-to-cursor/', '/guides/mcp-config-json/', '/guides/what-is-an-mcp-server/', '/cursor/', '/claude-code/', '/chatgpt/', '/ai/', '/about/', '/contact/',
  '/privacy/', '/terms/', '/editorial-policy/', '/corrections/', '/advertising/', '/?q=postgres', ...detail.map((s) => `/s/${s}/`), '/404.html']
  .filter((p) => LIVE || p.startsWith('/?') || p === '/404.html' || existsSync(join(SITE, p.split('?')[0], 'index.html')));
const failures = []; let runs = 0;
for (const [name, launcher] of [['chromium', chromium], ['webkit', webkit]]) {
  const browser = await launcher.launch();
  for (const [w, h] of [[390, 844], [1280, 800]]) for (const theme of ['dark', 'light']) {
    const ctx = await browser.newContext({viewport: {width: w, height: h}, colorScheme: theme});
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch (e) {} }, theme);
    const page = await ctx.newPage();
    for (const path of PATHS) {
      await page.goto(BASE + path, {waitUntil: 'load', timeout: 60000}).catch(() => page.goto(BASE + path, {waitUntil: 'load', timeout: 60000}));
      if (path.startsWith('/?')) await page.waitForSelector('#qview .row', {timeout: 30000}).catch(() => {});
      await page.waitForTimeout(400);
      await page.evaluate(AXE);
      const res = await page.evaluate(() => axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']}}));
      runs++;
      for (const v of res.violations) failures.push(`${name} ${w} ${theme} ${path}: ${v.id} (${v.impact}) ×${v.nodes.length} ${v.nodes[0].target.join(' ')} — ${v.help}`);
    }
    await ctx.close();
  }
  await browser.close();
}
if (server) server.close();
for (const f of [...new Set(failures)]) console.log('FAIL', f);
console.log(`${new Set(failures).size} axe violations over ${runs} page runs`);
process.exit(failures.length ? 1 : 0);
