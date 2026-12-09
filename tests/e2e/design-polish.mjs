/**
 * Design polish rules from the Dec 8 2026 A+ audit, Chromium + WebKit, 390 and 1280, dark and light.
 *
 *   node tests/e2e/design-polish.mjs <built-site-dir>
 *   LIVE_BASE=https://getmcpindex.com node tests/e2e/design-polish.mjs
 *
 * Each rule is a visible defect the audit found: a clipped hero glow, wrapped footer labels, CTAs at
 * different heights, hidden command text, browser-default chip fonts, a glued meta line, a missing
 * brand mark on phones, and a nav that forgets where you are. Pass 2 adds one type scale, chip job
 * links and AI-app chips that match plain pills.
 */
import {createServer} from 'node:http';
import {readFileSync, existsSync, statSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {chromium, webkit} from 'playwright';

const SITE = process.argv[2];
const LIVE = (process.env.LIVE_BASE || '').replace(/\/$/, '');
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
const fails = [];
const DETAIL = process.env.DETAIL_PATH || '/s/io-github-microsoft-playwright-mcp/';
for (const [bname, bt] of [['chromium', chromium], ['webkit', webkit]]) {
  const browser = await bt.launch();
  for (const w of [390, 1280]) for (const theme of ['dark', 'light']) {
    const at = `${bname} ${w} ${theme}`;
    const ctx = await browser.newContext({viewport: {width: w, height: 900}, colorScheme: theme});
    await ctx.route((u) => !u.href.startsWith(BASE), (r) => r.fulfill({status: 200, contentType: 'text/plain', body: ''}));
    const page = await ctx.newPage();
    const go = async (p) => { await page.goto(BASE + p, {waitUntil: 'load'}); await page.evaluate(() => document.fonts.ready); };

    await go('/');
    const hero = await page.evaluate(() => {
      const s = document.querySelector('#home-hero'), amb = document.querySelector('#amb');
      const ms = amb ? getComputedStyle(amb) : null;
      return {overflow: s && getComputedStyle(s).overflowX, ambMask: ms ? (ms.maskImage || ms.webkitMaskImage || 'none') : 'n/a',
        chipFonts: [...document.querySelectorAll('button.chip')].map((c) => getComputedStyle(c).fontSize)};
    });
    if (hero.overflow === 'hidden') fails.push(`${at} home: hero clips its glow into a box (overflow hidden)`);
    if (hero.ambMask === 'none') fails.push(`${at} home: ambient canvas has hard edges (no mask)`);
    if (hero.chipFonts.some((f) => f === '13.3333px')) fails.push(`${at} home: filter chips use the browser default button font`);

    // footer labels sit on one line
    const wrapped = await page.evaluate(() => [...document.querySelectorAll('.ft-cols a')].filter((a) => {
      const r = document.createRange(); r.selectNodeContents(a); const lines = new Set([...r.getClientRects()].map((x) => Math.round(x.top)));
      return lines.size > 1;
    }).map((a) => a.textContent.trim()));
    if (w >= 1280 && wrapped.length) fails.push(`${at} footer: wrapped labels ${wrapped.join(', ')}`);

    // brand mark visible on every width
    const mk = await page.evaluate(() => [...document.querySelectorAll('.hd .logo .mk, .ft .logo .mk')].map((m) => m.getBoundingClientRect().width));
    if (!mk.length || mk.some((x) => x < 20)) fails.push(`${at}: brand mark hidden (${mk})`);
    const ovf = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (ovf > 0) fails.push(`${at} home: horizontal overflow ${ovf}`);

    await go('/guides/');
    const ctas = await page.evaluate(() => [...document.querySelectorAll('.gcards .card, .grid .card')].map((c) => {
      const links = [...c.querySelectorAll('.link')].filter((a) => /Read guide/.test(a.textContent)); const r = c.getBoundingClientRect();
      return links.length ? {top: Math.round(r.top), gap: Math.round(r.bottom - links[links.length - 1].getBoundingClientRect().bottom)} : null;
    }).filter(Boolean));
    const rows = {}; for (const c of ctas) (rows[c.top] ||= []).push(c.gap);
    for (const [top, gaps] of Object.entries(rows)) if (Math.max(...gaps) - Math.min(...gaps) > 2) fails.push(`${at} guides: CTAs at different heights in row ${top} (${gaps})`);

    await go('/guides/add-mcp-server-to-cursor/');
    const steps = await page.evaluate(() => [...document.querySelectorAll('.step.card')].map((s) => {
      const n = s.querySelector('.no'), h = s.querySelector('.step-h'); if (!n || !h) return null;
      const a = n.getBoundingClientRect(), b = h.getBoundingClientRect(); return a.bottom > b.top && a.top < b.bottom;
    }).filter((x) => x !== null));
    if (steps.some((x) => !x)) fails.push(`${at} guide: step number sits on its own row`);

    await go('/category/browser-automation/');
    const cat = await page.evaluate(() => {
      const on = document.querySelector('.nav a.on'); const h1 = document.querySelector('main h1'); const p = h1 && h1.nextElementSibling;
      const fs = p ? parseFloat(getComputedStyle(p).fontSize) : 16;
      return {on: on && on.getAttribute('href'), gap: p ? Math.round(p.getBoundingClientRect().top - h1.getBoundingClientRect().bottom) : 99,
        measure: p ? p.getBoundingClientRect().width / fs : 0};
    });
    const wrapsUsed = await page.evaluate(() => [...document.querySelectorAll('#most-used .health')].filter((e) => { const r = document.createRange(); r.selectNodeContents(e); return new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size > 1; }).length);
    if (w >= 1280 && wrapsUsed) fails.push(`${at} category: ${wrapsUsed} most-used install counts wrap`);
    if (w >= 1280 && cat.on !== '/categories/') fails.push(`${at} category: nav highlights ${cat.on}, not Categories`);
    if (cat.gap < 12) fails.push(`${at} category: intro glued to the H1 (${cat.gap}px)`);
    if (cat.measure > 46) fails.push(`${at} category: intro line too long (${cat.measure.toFixed(0)}em)`);

    await go(DETAIL);
    const d = await page.evaluate(() => {
      const hidden = [...document.querySelectorAll('pre.code > code')].filter((c) => c.offsetParent && c.scrollWidth > c.clientWidth + 1).length;
      const m = document.querySelector('.d-meta'); const prev = m && m.previousElementSibling;
      return {hidden, metaGap: m && prev ? Math.round(m.getBoundingClientRect().top - prev.getBoundingClientRect().bottom) : 99};
    });
    if (d.hidden) fails.push(`${at} detail: ${d.hidden} code block(s) hide text behind the edge`);
    if (d.metaGap < 12) fails.push(`${at} detail: meta line glued to the card above (${d.metaGap}px)`);
    // pass 2: one type scale everywhere, job links as chips, AI-app chips match plain pills
    const SCALE = [12, 13, 14, 15, 16, 18, 24, 28, 34, 44, 52, 64];
    for (const p of ['/', '/?q=postgres', '/category/browser-automation/', DETAIL, '/best-mcp-servers/', '/categories/', '/guides/', '/guides/add-mcp-server-to-cursor/', '/about/', ...(LIVE ? [] : ['/404.html'])]) {
      await go(p);
      const off = await page.evaluate((scale) => {
        const out = {};
        for (const e of document.querySelectorAll('body *')) {
          if (!e.getClientRects().length || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
          const fs = Math.round(parseFloat(getComputedStyle(e).fontSize) * 100) / 100;
          if (!scale.includes(fs)) (out[fs] ||= e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className ? '.' + e.className.trim().split(/\s+/).join('.') : ''));
        }
        return out;
      }, SCALE);
      if (Object.keys(off).length) fails.push(`${at} ${p}: text sizes off the scale ${JSON.stringify(off)}`);
      if (p === '/') {
        const jobs = await page.evaluate(() => {
          const box = document.querySelector('.jobs'); if (!box) return null;
          const links = [...box.querySelectorAll('a')];
          return {n: links.length, notChip: links.filter((a) => !a.classList.contains('chip')).length,
            underlined: links.filter((a) => getComputedStyle(a).textDecorationLine.includes('underline')).length, slashes: / \/ /.test(box.textContent)};
        });
        if (!jobs || !jobs.n || jobs.notChip || jobs.underlined || jobs.slashes) fails.push(`${at} home: job links are not chips ${JSON.stringify(jobs)}`);
        const ai = await page.evaluate(() => {
          const a = document.querySelector('.pill.ai'); if (!a) return null;
          const ref = document.createElement('span'); ref.className = 'pill'; ref.textContent = 'x'; a.parentElement.appendChild(ref);
          const pick = (e) => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopColor, c.color].join(' '); };
          const r = {ai: pick(a), plain: pick(ref)}; ref.remove(); return r;
        });
        if (ai && ai.ai !== ai.plain) fails.push(`${at} home: AI-app chips tinted differently from plain pills ${JSON.stringify(ai)}`);
      }
    }
    // pass 3: install counts on AI-app hub cards sit at the card's right edge even when the badges wrap; guide sidebar chips are links
    await go('/chatgpt/');
    const cnt = await page.evaluate(() => [...document.querySelectorAll('.card .n.muted')].filter((n) => /\/wk/.test(n.textContent)).map((n) => {
      const c = n.closest('.card'); const cs = getComputedStyle(c); return Math.round(c.getBoundingClientRect().right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth) - n.getBoundingClientRect().right); }));
    if (!cnt.length || cnt.some((d) => Math.abs(d) > 2)) fails.push(`${at} /chatgpt/: install counts not at the card edge (${cnt})`);
    await go('/best-mcp-servers/');
    const orphans = await page.evaluate(() => [...document.querySelectorAll('.kicker')].filter((k) => k.getClientRects().length).map((k) => {
      const r = document.createRange(); r.selectNodeContents(k); const rows = {};
      for (const q of r.getClientRects()) { const t = Math.round(q.top); rows[t] = Math.max(rows[t] || 0, q.right - q.left + (rows[t] ? 0 : 0)); }
      const w = Object.entries(rows).sort((a, b) => a[0] - b[0]).map((e) => e[1]); return w.length > 1 && w[w.length - 1] < 0.3 * Math.max(...w) ? k.textContent.trim().slice(-20) : null; }).filter(Boolean));
    if (orphans.length) fails.push(`${at} /best-mcp-servers/: kicker leaves an orphan word on its last line (${orphans})`);
    await go('/guides/add-mcp-server-to-chatgpt/');
    const gd = await page.evaluate(() => ({faq: document.querySelectorAll('.faq details').length, deadPills: [...document.querySelectorAll('span.pill')].length,
      toc: [...document.querySelectorAll('.toc a')].filter((a) => !a.getAttribute('href')).length}));
    if (!gd.faq || gd.deadPills || gd.toc) fails.push(`${at} guide: empty Questions, pills that are not links, or dead TOC entries ${JSON.stringify(gd)}`);
    // pass 4: license once on server pages; AI-app hub list headings say "ready to paste"
    await go(DETAIL);
    const lic = await page.evaluate(() => [...document.querySelectorAll('dt')].filter((d) => d.textContent.trim() === 'License').length);
    if (lic > 1) fails.push(`${at} detail: license shown ${lic} times`);
    for (const hub of ['/chatgpt/', '/cursor/', '/claude-code/', '/codex/', '/gemini/']) {
      await go(hub);
      const h2 = await page.evaluate(() => [...document.querySelectorAll('h2')].map((h) => h.textContent.trim()).filter((t) => /^Most installed/.test(t)));
      if (h2.some((t) => / line$/.test(t))) fails.push(`${at} ${hub}: list heading says "line" over pasted blocks (${h2})`);
    }
    await ctx.close();
  }
  await browser.close();
}
if (server) server.close();
console.log(JSON.stringify({fails}, null, 1));
process.exit(fails.length ? 1 : 0);
