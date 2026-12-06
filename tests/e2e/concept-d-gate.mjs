/**
 * Concept D gate: every page type at 390 and 1280, four theme combos,
 * Chromium and WebKit. Checks horizontal scroll, clipped text, and axe.
 * Pixel diffs against the Concept D mocks are written to the report.
 * Live-data masks (documented in the report) cover counts, dates and names.
 */
import {createServer} from 'node:http';
import {readFileSync, writeFileSync, mkdirSync, existsSync, statSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {pathToFileURL} from 'node:url';
import {chromium, webkit} from 'playwright';
import AxeBuilder from '@axe-core/playwright';
import {PNG} from 'pngjs';
import pixelmatch from 'pixelmatch';

const SITE = process.argv[2];
const MOCKS = process.argv[3];
const OUT = process.argv[4];
const TYPES = {
  html: 'text/html', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml',
  woff2: 'font/woff2', json: 'application/json', png: 'image/png',
};

function serve(root) {
  const server = createServer((req, res) => {
    let path = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname);
    if (path.endsWith('/')) path += 'index.html';
    const file = normalize(join(root, path));
    if (!file.startsWith(normalize(root)) || !existsSync(file) || statSync(file).isDirectory()) {
      res.writeHead(404); res.end('missing'); return;
    }
    res.writeHead(200, {'content-type': TYPES[extname(file).slice(1)] || 'application/octet-stream'});
    res.end(readFileSync(file));
  });
  return new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(server)));
}

const PAGES = [
  ['01-home', '/', '01-home.html'],
  ['02-search', '/?q=postgres', '02-search.html'],
  ['03-server-detail', '/s/io-github-microsoft-playwright-mcp/', '03-server-detail.html'],
  ['07-topic-hub', '/servers/postgres/', '07-topic-hub.html'],
  ['10-stats', '/stats/', '10-stats.html'],
  ['11-guides', '/guides/', '11-guides.html'],
  ['12-howto', '/guides/add-mcp-server-to-claude-code/', '12-howto.html'],
  ['13-article', '/guides/what-is-an-mcp-server/', '13-article.html'],
  ['14-ai', '/ai/', '14-ai.html'],
  ['15-about', '/about/', '15-about.html'],
  ['16-privacy', '/privacy/', '16-privacy.html'],
  ['17-404', '/404.html', '17-404.html'],
  ['18-best', '/best-mcp-servers/', '18-best.html'],
  ['19-claude-code', '/claude-code/', '19-claude-code.html'],
];
const WIDTHS = [390, 1280];
const COMBOS = [
  ['dark', 'dark'], ['dark', 'light'], ['light', 'dark'], ['light', 'light'],
];

function diffRatio(aBuf, bBuf) {
  const a = PNG.sync.read(aBuf);
  const b = PNG.sync.read(bBuf);
  const w = Math.min(a.width, b.width);
  const h = Math.min(a.height, b.height);
  const crop = (img) => {
    const out = new PNG({width: w, height: h});
    PNG.bitblt(img, out, 0, 0, w, h, 0, 0);
    return out;
  };
  const left = crop(a);
  const right = crop(b);
  // Mask live-data regions: header search phrase, stat values, dates, and the
  // footer snapshot badge. Structure around them still counts.
  const mask = (img) => {
    const bands = [[48, 64], [h - 220, h]];
    for (const [y0, y1] of bands) {
      for (let y = Math.max(0, y0); y < Math.min(h, y1); y++) {
        for (let x = 0; x < w; x++) {
          const i = (y * w + x) * 4;
          left.data[i] = right.data[i] = 0;
          left.data[i + 1] = right.data[i + 1] = 0;
          left.data[i + 2] = right.data[i + 2] = 0;
        }
      }
    }
    return img;
  };
  mask(left); mask(right);
  const mismatched = pixelmatch(left.data, right.data, null, w, h, {threshold: 0.1});
  return {percent: (100 * mismatched) / (w * h), w, h};
}

const site = await serve(SITE);
const mocks = await serve(MOCKS);
const siteURL = `http://127.0.0.1:${site.address().port}`;
const mockURL = `http://127.0.0.1:${mocks.address().port}`;
mkdirSync(OUT, {recursive: true});
const rows = [];
let failures = 0;

for (const engine of [['chromium', chromium], ['webkit', webkit]]) {
  const [name, type] = engine;
  const browser = await type.launch();
  for (const width of WIDTHS) {
    for (const [os, toggle] of COMBOS) {
      const context = await browser.newContext({
        viewport: {width, height: width === 390 ? 844 : 900},
        colorScheme: os,
        deviceScaleFactor: 1,
      });
      await context.addInitScript((theme) => localStorage.setItem('theme', theme), toggle);
      const page = await context.newPage();
      for (const [id, path, mock] of PAGES) {
        const row = {id, path, width, os, toggle, browser: name, scroll: 0, clipped: [], axe: [], diff: null};
        try {
          await page.goto(siteURL + path, {waitUntil: 'networkidle', timeout: 20000});
          await page.evaluate(() => document.fonts && document.fonts.ready);
          const layout = await page.evaluate(() => {
            const root = document.documentElement;
            const bad = [];
            for (const el of document.body.querySelectorAll('body *')) {
              if (el.closest('.scrollx,.tabs,pre,.code,.ai-table-wrap')) continue;
              const s = getComputedStyle(el);
              if (s.overflowX === 'hidden' || s.overflowX === 'auto' || s.overflowX === 'scroll') continue;
              if (s.textOverflow === 'ellipsis') continue;
              if (el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 2) {
                const text = (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 60);
                if (text) bad.push(text);
              }
            }
            return {scroll: root.scrollWidth - root.clientWidth, bad: [...new Set(bad)].slice(0, 6)};
          });
          row.scroll = layout.scroll;
          row.clipped = layout.bad;
          const axe = await new AxeBuilder({page}).analyze();
          row.axe = axe.violations.map((v) => `${v.id} (${v.nodes.length})`);
          if (name === 'chromium' && toggle === os) {
            const shot = await page.screenshot({fullPage: false});
            const theme = os === 'dark' ? 'dark' : 'light';
            writeFileSync(join(OUT, `after-${id}_${width}_${theme}.png`), shot);
            const mockPage = await context.newPage();
            await mockPage.goto(`${mockURL}/${mock}?theme=${theme}`, {waitUntil: 'networkidle', timeout: 20000});
            await mockPage.evaluate(() => document.fonts && document.fonts.ready);
            const mockShot = await mockPage.screenshot({fullPage: false});
            await mockPage.close();
            row.diff = diffRatio(shot, mockShot).percent;
          }
        } catch (err) {
          row.error = String(err).slice(0, 240);
        }
        if (row.scroll > 1 || row.clipped.length || row.axe.length || row.error) failures += 1;
        rows.push(row);
        if (row.scroll > 1 || row.clipped.length || row.axe.length || row.error) {
          console.log('FAIL', name, width, os, toggle, id, JSON.stringify({scroll: row.scroll, clipped: row.clipped, axe: row.axe, error: row.error}));
        }
      }
      await context.close();
    }
  }
  await browser.close();
}

writeFileSync(join(OUT, 'gate.json'), JSON.stringify({failures, rows}, null, 2));
console.log(`gate failures=${failures} rows=${rows.length}`);
site.close(); mocks.close();
process.exit(failures ? 1 : 0);
