/**
 * Every control on every page type, Chromium + WebKit, 390 and 1280, both themes.
 *
 *   node tests/e2e/controls.mjs <built-site-dir>            (serves the build locally)
 *   LIVE_BASE=https://getmcpindex.com node tests/e2e/controls.mjs   (runs on production)
 *
 * Per page: theme switch, mobile menu, Cmd/Ctrl+K, every visible Install/Copy button
 * (exact command reaches the clipboard, "Copied" appears, label restores), every tab
 * and quick-install tab (panel swaps), every disclosure, every filter chip, the search
 * box, the Build-stack form (success and failure), the config form, the Movers strip
 * (data and no-data), and the search-results view. A page type that should carry a
 * control and has none is a failure, so a control cannot vanish silently.
 */
import {createServer} from 'node:http';
import {readFileSync, existsSync, statSync, readdirSync} from 'node:fs';
import {extname, join, normalize} from 'node:path';
import {chromium, webkit} from 'playwright';

const SITE = process.argv[2];
const LIVE = process.env.LIVE_BASE || '';
const ONLY = process.env.CONTROLS_ONLY ? new RegExp(process.env.CONTROLS_ONLY) : null;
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
const failures = [];

/* page types and the controls each must carry (>= counts of visible-or-panel controls) */
const liveSlugs = async () => {
  const html = await (await fetch(BASE + '/best-mcp-servers/')).text();
  return [...new Set([...html.matchAll(/href="\/s\/([a-z0-9-]+)\/?"/g)].map((m) => m[1]))].slice(0, 3);
};
const detailSlugs = LIVE
  ? await liveSlugs()
  : (existsSync(join(SITE, 's')) ? readdirSync(join(SITE, 's')).filter((d) => existsSync(join(SITE, 's', d, 'index.html'))).slice(0, 2) : []);
const PAGES = [
  {path: '/', want: {copy: 1, search: true, stack: true, chips: true}},
  {path: '/catalog/2/', want: {}},
  {path: '/best-mcp-servers/', want: {copy: 3}},
  {path: '/top-mcp-servers/', want: {}},
  {path: '/new-mcp-servers/', want: {}},
  {path: '/mcp-clients/', want: {}},
  {path: '/model-context-protocol/', want: {}},
  {path: '/what-is-webmcp/', want: {}},
  {path: '/categories/', want: {}},
  {path: '/category/databases/', want: {}},
  {path: '/servers/', want: {}},
  {path: '/servers/postgres/', want: {copy: 1}},
  {path: '/remote/', want: {}},
  {path: '/stats/', want: {}},
  {path: '/state-of-mcp/', want: {copy: 1}},
  {path: '/badge/', want: {copy: 3}},
  {path: '/guides/', want: {}},
  {path: '/guides/add-mcp-server-to-cursor/', want: {copy: 1}},
  {path: '/guides/add-mcp-server-to-claude-code/', want: {copy: 1}},
  {path: '/guides/add-mcp-server-to-codex/', want: {copy: 1}},
  {path: '/guides/add-mcp-server-to-chatgpt/', want: {}},
  {path: '/guides/add-mcp-server-to-gemini-cli/', want: {copy: 1}},
  {path: '/guides/add-mcp-server-to-claude-desktop/', want: {copy: 1}},
  {path: '/guides/add-mcp-server-to-opencode/', want: {copy: 1}},
  {path: '/guides/mcp-config-json/', want: {copy: 1}},
  {path: '/guides/what-is-an-mcp-server/', want: {}},
  {path: '/guides/local-vs-remote-mcp-servers/', want: {}},
  {path: '/guides/free-mcp-servers/', want: {}},
  {path: '/cursor/', want: {copy: 1}},
  {path: '/claude-code/', want: {copy: 1}},
  {path: '/codex/', want: {copy: 1}},
  {path: '/chatgpt/', want: {}},
  {path: '/gemini/', want: {copy: 1}},
  {path: '/ai/', want: {copy: 4}},
  {path: '/about/', want: {}},
  {path: '/contact/', want: {}},
  {path: '/privacy/', want: {}},
  {path: '/terms/', want: {}},
  {path: '/editorial-policy/', want: {}},
  {path: '/corrections/', want: {}},
  {path: '/advertising/', want: {}},
  ...detailSlugs.map((s) => ({path: `/s/${s}/`, want: {copy: 1, tabs: 2, qtabs: 2}})),
  {path: '/404.html', want: {}},
].filter((p) => LIVE || p.path === '/404.html' || existsSync(join(SITE, p.path, 'index.html')) || existsSync(join(SITE, p.path)))
 .filter((p) => !ONLY || ONLY.test(p.path));

const norm = (s) => String(s).replace(/\s+/g, ' ').trim();

/* make the clipboard observable in both engines; Chromium also gets the real one */
const CLIP_STUB = () => {
  window.__clip = [];
  const wrap = (obj) => {
    const orig = obj.writeText && obj.writeText.bind(obj);
    obj.writeText = (t) => { window.__clip.push(String(t)); return orig ? orig(t).catch(() => {}) : Promise.resolve(); };
  };
  try { if (navigator.clipboard) wrap(navigator.clipboard); } catch (e) {}
  const ex = document.execCommand && document.execCommand.bind(document);
  document.execCommand = (c, ...r) => { if (c === 'copy') { const a = document.activeElement; const sel = (a && a.value) || String(getSelection()); if (sel) window.__clip.push(String(sel)); } return ex ? ex(c, ...r) : true; };
};

async function checkCopyButtons(page, fail, where) {
  // the install tabs type their command out; compare only once the text has settled
  await page.waitForFunction(() => !document.querySelector('[data-typing]'), null, {timeout: 5000}).catch(() => {});
  const hosts = await page.evaluate(() => [...document.querySelectorAll('[data-copy]')].map((h, i) => {
    h.setAttribute('data-ctl', i);
    const btn = h.matches('button,.copy') ? h : h.querySelector('button.copy,button.cbtn,.copy');
    const r = btn ? btn.getBoundingClientRect() : {width: 0, height: 0};
    const cs = btn ? getComputedStyle(btn) : {visibility: 'hidden', display: 'none'};
    const vis = !!btn && r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && !btn.closest('[hidden]') && !btn.closest('.cbtn-slot');
    const sample = h.matches('button') ? null : h.querySelector('code, .tx') || (h.matches('pre,.code') ? h : null);
    const clipped = sample ? Math.max(0, sample.scrollWidth - sample.clientWidth) : 0;
    return {i, vis, clipped, tag: h.tagName, label: btn ? btn.getAttribute('aria-label') : null, cmd: h.getAttribute('data-copy'), shown: sample ? sample.textContent : null};
  }));
  let n = 0; const pending = [];
  for (const h of hosts) {
    if (!h.vis) continue;
    n++;
    const sel = `[data-ctl="${h.i}"]`, host = page.locator(sel).first();
    const btn = host.evaluate((x) => x.matches('button,.copy') ? 'self' : 'child').then((k) => k === 'self' ? host : host.locator('button.copy, button.cbtn, .copy').first());
    const b = await btn;
    const tag = `${where}: "${h.label || h.cmd.slice(0, 30)}"`;
    // the command itself must be well-formed and equal to what the page shows next to the button
    if (!h.cmd || !h.cmd.trim()) fail(`${tag} copies nothing`);
    if (h.clipped > 1 && (page.viewportSize() || {}).width <= 640) fail(`${tag}: the command is cut off by ${h.clipped}px on a phone; it must wrap`);
    if (/undefined|\[object|&amp;|&quot;|&lt;|&gt;/.test(h.cmd)) fail(`${tag} copies a broken string: ${h.cmd.slice(0, 60)}`);
    if (h.shown != null && norm(h.shown).replace(/^\$ ?/, '') !== norm(h.cmd)) fail(`${tag} copies "${norm(h.cmd).slice(0, 50)}…" but the page shows "${norm(h.shown).slice(0, 50)}…"`);
    if (/claude mcp add/.test(h.cmd) && !/^claude mcp add --transport (stdio|http|sse) \S+ (-- \S.*|https?:\/\/\S+|URL)$/.test(h.cmd.trim())) fail(`${tag} is not a valid claude mcp add command: ${h.cmd}`);
    try { await b.scrollIntoViewIfNeeded({timeout: 3000}); } catch (e) { fail(`${tag}: button is not reachable (hidden, covered or moving)`); continue; }
    const before = await b.evaluate((x) => ({html: x.innerHTML, w: Math.round(x.getBoundingClientRect().width), done: x.classList.contains('done')}));
    const hostH = await host.evaluate((x) => Math.round(x.getBoundingClientRect().height));
    await page.evaluate(() => { window.__clip = []; });
    await b.click(); await page.waitForTimeout(120);
    const hostAfter = await host.evaluate((x) => Math.round(x.getBoundingClientRect().height));
    // Dec 16: the width probe for Copied inherited pre.code .copy{right:8px}, stretched to ~11,000px and ballooned the box for 1.6 s; +19px on phones is the code rewrapping when the button reads Copied
    if (hostAfter - hostH > 80) fail(`${tag}: the copy box grows ${hostH}→${hostAfter}px on Copied`);
    const clip = await page.evaluate(() => window.__clip.slice());
    if (clip[clip.length - 1] !== h.cmd) fail(`${tag}: clipboard got ${JSON.stringify((clip[clip.length - 1] || '').slice(0, 60))}, expected ${JSON.stringify(h.cmd.slice(0, 60))}`);
    const st = await b.evaluate((x) => { const r = x.getBoundingClientRect(); return {text: x.innerText.trim(), w: Math.round(r.width), over: x.scrollWidth - x.clientWidth, vis: r.width > 0 && r.height > 0 && getComputedStyle(x).visibility !== 'hidden'}; });
    if (!/copied/i.test(st.text) || !st.vis) fail(`${tag}: no visible "Copied" state (shows "${st.text}")`);
    if (st.over > 1) fail(`${tag}: "Copied" label is clipped by ${st.over}px`);
    if (!before.done && Math.abs(st.w - before.w) > 2 && /cbtn/.test(await b.getAttribute('class'))) fail(`${tag}: button width jumps ${before.w}→${st.w}px on Copied`);
    if (page.__engine === 'chromium') {
      const real = await page.evaluate(() => navigator.clipboard.readText().catch(() => null));
      if (real !== null && real !== h.cmd) fail(`${tag}: real clipboard holds ${JSON.stringify((real || '').slice(0, 50))}`);
    }
    pending.push({b, tag, before});
  }
  // every label must return to its original once the confirmation times out
  if (pending.length) {
    await page.waitForTimeout(1900);
    for (const p of pending) if (!p.before.done && (await p.b.innerHTML()) !== p.before.html) fail(`${p.tag}: label does not return to its original after Copied`);
  }
  return n;
}

async function checkTabs(page, fail, where) {
  const lists = await page.locator('[role=tablist]').count();
  let copies = 0;
  for (let l = 0; l < lists; l++) {
    const tl = page.locator('[role=tablist]').nth(l);
    const tabs = tl.locator('[role=tab]'); const n = await tabs.count();
    for (let i = 0; i < n; i++) {
      await tabs.nth(i).scrollIntoViewIfNeeded(); await tabs.nth(i).click();
      const st = await tl.evaluate((list) => [...list.querySelectorAll('[role=tab]')].map((t) => { const p = document.getElementById(t.getAttribute('aria-controls')); const r = p && p.getBoundingClientRect(); return {sel: t.getAttribute('aria-selected'), shown: !!p && r.height > 0 && getComputedStyle(p).visibility !== 'hidden'}; }));
      st.forEach((s, j) => { if ((j === i) !== (s.sel === 'true')) fail(`${where}: tab ${j + 1} aria-selected=${s.sel} after clicking tab ${i + 1}`); if ((j === i) !== s.shown) fail(`${where}: panel ${j + 1} ${s.shown ? 'visible' : 'hidden'} after clicking tab ${i + 1}`); });
      copies += await checkCopyButtons(page, fail, `${where} tab ${i + 1}`);
    }
    if (n > 1) {
      await tabs.nth(0).click(); await tabs.nth(0).focus(); await page.keyboard.press('ArrowRight');
      if (await tabs.nth(1).getAttribute('aria-selected') !== 'true') fail(`${where}: ArrowRight does not move to the next tab`);
      await page.keyboard.press('ArrowLeft');
      if (await tabs.nth(0).getAttribute('aria-selected') !== 'true') fail(`${where}: ArrowLeft does not move back`);
    }
  }
  return {lists, copies};
}

async function checkQuickTabs(page, fail, where) {
  const boxes = await page.locator('.quick-install').count();
  for (let b = 0; b < boxes; b++) {
    const box = page.locator('.quick-install').nth(b); const tabs = box.locator('.qtab'); const n = await tabs.count();
    for (let i = 0; i < n; i++) {
      if (!(await tabs.nth(i).isVisible())) continue; // a tab hidden on purpose at this width (hide-m) is not a control here
      await tabs.nth(i).scrollIntoViewIfNeeded(); await tabs.nth(i).click();
      const st = await box.evaluate((x) => [...x.querySelectorAll('.qtab')].map((t) => { const p = x.querySelector(`.qpanel[data-qpanel="${t.getAttribute('data-qtab')}"]`); return {on: t.classList.contains('on'), shown: !!p && p.getBoundingClientRect().height > 0}; }));
      st.forEach((s, j) => { if ((j === i) !== s.on) fail(`${where}: quick tab ${j + 1} ${s.on ? 'on' : 'off'} after clicking ${i + 1}`); if ((j === i) !== s.shown) fail(`${where}: quick panel ${j + 1} ${s.shown ? 'shown' : 'hidden'} after clicking tab ${i + 1}`); });
      await checkCopyButtons(page, fail, `${where} quick tab ${i + 1}`);
    }
  }
  return boxes;
}

async function checkDisclosures(page, fail, where) {
  const n = await page.locator('main details > summary, .cat-browse summary').count();
  for (let i = 0; i < n; i++) {
    const sm = page.locator('main details > summary, .cat-browse summary').nth(i);
    if (!(await sm.isVisible())) continue;
    const d = sm.locator('xpath=..');
    const was = await d.evaluate((x) => x.open);
    await sm.scrollIntoViewIfNeeded(); await sm.click();
    if ((await d.evaluate((x) => x.open)) === was) fail(`${where}: disclosure ${i + 1} does not toggle`);
    else if (!was) {
      const shown = await d.evaluate((x) => [...x.children].filter((c) => c.tagName !== 'SUMMARY').some((c) => c.getBoundingClientRect().height > 0));
      if (!shown) fail(`${where}: disclosure ${i + 1} opens to nothing visible`);
    }
    await sm.click();
  }
  return n;
}

const MOVERS = [
  {name: 'a/new-server', title: 'A brand new server', slug: 'a-new-server', category: 'Databases', rank: 476, rank_delta: 35336, is_new: true},
  {name: 'b/climber', title: 'Climbing server', slug: 'b-climber', category: 'Developer Tools', rank: 20, rank_delta: 12, is_new: false},
  {name: 'c/held', title: 'Holds position', slug: 'c-held', category: 'Security', rank: 30, rank_delta: 0, is_new: false},
  {name: 'd/untracked', title: 'Untracked server with a rather long title that must truncate cleanly', slug: 'd-untracked', category: 'Cloud', rank: 99, rank_delta: null, is_new: false},
];
async function withData(ctx, page, movers) {
  // the home page binds data.json to a hash; the test serves a matching pair
  await page.route(/\/data\.json(\?.*)?$/, async (route) => {
    const res = await route.fetch(); const j = JSON.parse(await res.text()); j.movers = movers;
    await route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify(j)});
  });
  await page.route((u) => u.pathname === '/' || u.pathname === '/index.html', async (route) => {
    const res = await route.fetch(); let t = await res.text();
    t = t.replace(/\sdata-snapshot-sha256="[^"]*"/, '');
    await route.fulfill({status: 200, contentType: 'text/html', body: t});
  });
}
async function checkMovers(ctx, fail, where, w) {
  for (const [label, movers] of [['data', MOVERS], ['no-data', []]]) {
    const page = await ctx.newPage(); page.setDefaultTimeout(8000); page.setDefaultNavigationTimeout(60000);
    await withData(ctx, page, movers);
    await page.goto(BASE + '/', {waitUntil: 'load'});
    const dataJson = page.waitForResponse((r) => /\/data\.json(\?|$)/.test(r.url()) && r.ok(), {timeout: 20000});
    await page.locator('#q').focus();
    await dataJson.catch(() => {});
    if (label === 'data') {
      await page.waitForFunction(() => {
        const m = document.getElementById('movers');
        return m && !m.hidden && m.getBoundingClientRect().height > 40 && m.querySelectorAll('.mover').length > 0;
      }, null, {timeout: 15000}).catch(() => {});
    } else {
      // data.json has been applied; the empty strip must stay hidden
      await page.waitForTimeout(50);
    }
    const el = await page.evaluate(() => { const m = document.getElementById('movers'); if (!m) return null; const r = m.getBoundingClientRect(); const cs = getComputedStyle(m); return {display: cs.display, h: Math.round(r.height), text: m.innerText}; });
    if (!el) { fail(`${where} movers ${label}: #movers is missing`); await page.close(); continue; }
    if (label === 'no-data') {
      if (el.display !== 'none' || el.h !== 0) fail(`${where} movers no-data: the empty strip still takes space (display ${el.display}, ${el.h}px)`);
    } else {
      if (el.display === 'none' || el.h < 40) fail(`${where} movers data: strip is not shown (display ${el.display}, ${el.h}px)`);
      else {
        const chips = await page.evaluate(() => [...document.querySelectorAll('#movers .mover')].map((c) => {
          const r = c.getBoundingClientRect(), cs = getComputedStyle(c);
          const tag = c.querySelector('.mv'), nm = c.querySelector('.mvn'), sub = c.querySelector('.mvs');
          const gap = (a, b) => Math.round(b.getBoundingClientRect().left - a.getBoundingClientRect().right);
          return {w: Math.round(r.width), h: Math.round(r.height), border: parseFloat(cs.borderTopWidth) > 0 || cs.backgroundColor !== 'rgba(0, 0, 0, 0)', pad: parseFloat(cs.paddingLeft), text: c.innerText.replace(/\s+/g, ' '), gapTagName: tag && nm ? gap(tag, nm) : -1, nameSubStacked: nm && sub ? sub.getBoundingClientRect().top >= nm.getBoundingClientRect().bottom - 1 || gap(nm, sub) >= 4 : false, href: c.getAttribute('href')};
        }));
        if (chips.length !== MOVERS.length) fail(`${where} movers data: ${chips.length} chips, expected ${MOVERS.length}`);
        chips.forEach((c) => {
          if (!c.border || c.pad < 8) fail(`${where} movers: chip "${c.text.slice(0, 30)}" is unstyled (no border/background or padding ${c.pad}px)`);
          if (c.gapTagName < 4) fail(`${where} movers: tag is glued to the name in "${c.text.slice(0, 40)}" (gap ${c.gapTagName}px)`);
          if (!c.nameSubStacked) fail(`${where} movers: name and sub-label overlap in "${c.text.slice(0, 40)}"`);
          if (/▲\d{4,}/.test(c.text)) fail(`${where} movers: absurd climb shown for a new server: "${c.text.slice(0, 40)}"`);
        });
        if (!chips.some((c) => /NEW/.test(c.text))) fail(`${where} movers: no NEW tag`);
        if (!chips.some((c) => /▲12/.test(c.text))) fail(`${where} movers: no ▲12 climb tag`);
        const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        if (over > 0) fail(`${where} movers: the page overflows sideways by ${over}px`);
        const label0 = await page.evaluate(() => { const l = document.querySelector('#movers .movers-l'); const t = document.querySelector('#movers .movers-track'); return l && t ? Math.round(t.getBoundingClientRect().left - l.getBoundingClientRect().right) : -1; });
        if (label0 < 4 && w >= 700) fail(`${where} movers: the "Movers" label is glued to the first chip (${label0}px)`);
      }
    }
    await page.close();
  }
}

async function checkStack(page, fail, where) {
  const form = page.locator('.stack-form').first();
  if (!(await form.count())) return false;
  await form.scrollIntoViewIfNeeded();
  const input = form.locator('input').first(), submit = form.locator('button[type=submit], button:not([type])').first();
  if (!(await submit.count())) fail(`${where}: Build stack has no submit button`);
  const out = page.locator('.stack-out').first();
  // success: three picks replace the defaults and link to server pages
  await page.route('**/api/ai/stack', (route) => route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify({picks: [{slug: 'pg-one', title: 'Postgres One', category: 'Databases', npm_weekly: 1234}, {slug: 'pg-two', title: 'Postgres Two', category: 'Databases'}]})}));
  await input.fill('Next.js app with Postgres'); await submit.click(); await page.waitForTimeout(400);
  const cards = await out.evaluate((o) => [...o.querySelectorAll('a')].map((a) => [a.getAttribute('href'), a.innerText.replace(/\s+/g, ' ')]));
  if (cards.length !== 2 || cards[0][0] !== '/s/pg-one' || !/Postgres One/.test(cards[0][1]) || !/1,234 npm/.test(cards[0][1])) fail(`${where}: Build stack did not render the returned picks (${JSON.stringify(cards).slice(0, 120)})`);
  // failure: the visitor must be told, and the page must stay usable
  await page.unroute('**/api/ai/stack');
  await page.route('**/api/ai/stack', (route) => route.abort());
  await input.fill('anything'); await submit.click(); await page.waitForTimeout(500);
  const msg = await page.evaluate(() => { const f = document.querySelector('.stack-form'); const s = f && f.parentNode.querySelector('.stack-err, [role=status]'); return s ? {text: s.textContent.trim(), h: s.getBoundingClientRect().height} : null; });
  if (!msg || msg.h < 10 || msg.text.length < 10) fail(`${where}: a failed Build stack gives the visitor no message`);
  await page.unroute('**/api/ai/stack');
  return true;
}

async function checkConfigForm(page, fail, where) {
  const form = page.locator('form.ai-config').first();
  if (!(await form.count())) return false;
  await page.route('**/api/ai/config', (route) => route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify({summary: 'Ready.', install: {command: 'claude mcp add x'}})}));
  await form.locator('input').first().fill('hello'); await form.locator('button').first().click(); await page.waitForTimeout(400);
  const t = await page.evaluate(() => { const o = document.querySelector('.ai-out'); return o && !o.hidden ? o.textContent : null; });
  if (!t || !/claude mcp add x/.test(t)) fail(`${where}: the config form shows nothing after submit`);
  await page.unroute('**/api/ai/config');
  return true;
}

async function checkHomeSearchAndChips(page, fail, where) {
  const hq = page.locator('#hq');
  if (await hq.count()) {
    // a visitor types: focus must stay in a search box and keep every character
    const active = () => page.evaluate(() => { const a = document.activeElement; return {tag: a && a.tagName, id: a && a.id, value: a && a.value, vis: !!a && a.getBoundingClientRect().height > 0}; });
    await hq.scrollIntoViewIfNeeded(); await hq.click();
    await page.keyboard.type('postgres', {delay: 90});
    await page.waitForFunction(() => document.querySelectorAll('#qview .row').length > 0, null, {timeout: 20000}).catch(() => {});
    let a = await active();
    if (a.tag !== 'INPUT' || a.value !== 'postgres' || !a.vis) fail(`${where}: typing "postgres" in the hero search loses focus or characters (active ${a.tag}#${a.id} = ${JSON.stringify(a.value)})`);
    const nRows = await page.locator('#qview .row').count();
    if (nRows < 1) fail(`${where}: typing "postgres" shows no results`);
    await page.keyboard.type('zzzqq', {delay: 60}); await page.waitForTimeout(700);
    if (await page.locator('#qview .row').count() !== 0) fail(`${where}: a nonsense query still lists rows`);
    if (!(await page.evaluate(() => /no servers|no match|nothing/i.test((document.getElementById('qview') || {}).innerText || '') || /no servers match/i.test(document.body.innerText)))) fail(`${where}: a nonsense query shows no empty state`);
    await page.keyboard.press('Control+a'); await page.keyboard.press('Backspace'); await page.waitForTimeout(700);
    const back = await page.evaluate(() => { const h = document.getElementById('hq'); return {vis: h.getBoundingClientRect().height > 0, v: h.value, query: document.documentElement.classList.contains('is-query')}; });
    if (back.query || !back.vis || back.v !== '') fail(`${where}: clearing the search does not bring the hero back (is-query ${back.query}, hero search visible ${back.vis}, value ${JSON.stringify(back.v)})`);
  }
  // catalog search box + filter chips (the snapshot loads on first interaction)
  const q = page.locator('#q');
  if (await q.count()) {
    await q.scrollIntoViewIfNeeded(); await q.focus(); await page.waitForSelector('#filters .chip', {timeout: 20000});
    await page.waitForFunction(() => !document.querySelector('#rows .loading') && document.querySelectorAll('#rows .row').length > 0, null, {timeout: 20000}).catch(() => {});
    const count = () => page.locator('#count').innerText();
    const c0 = await count();
    await q.fill('postgres'); await page.waitForTimeout(600);
    const typed = await page.evaluate(() => { const a = document.activeElement; return {id: a && a.id, v: a && a.value, rows: document.querySelectorAll('#qview .row').length, vis: !!a && a.getBoundingClientRect().height > 0}; });
    if (!typed.vis || typed.v !== 'postgres' || typed.rows < 1) fail(`${where}: typing in the catalog search loses focus or shows no results (active #${typed.id} = ${JSON.stringify(typed.v)}, ${typed.rows} rows)`);
    await page.locator('#qv-q').fill(''); await page.waitForTimeout(600);
    if (!(await q.isVisible())) fail(`${where}: clearing the search does not bring the catalog back`);
    if ((await count()) !== c0) fail(`${where}: clearing the search leaves the catalog count at "${await count()}", expected "${c0}"`);
    const chips = page.locator('#filters .chip, .cat-browse .chip');
    const n = await chips.count();
    for (let i = 0; i < Math.min(n, 6); i++) {
      const c = chips.nth(i);
      if (!(await c.isVisible())) continue;
      const lab = norm(await c.innerText());
      await c.scrollIntoViewIfNeeded(); await c.click(); await page.waitForTimeout(300);
      if (!(await c.evaluate((x) => x.classList.contains('active') || x.getAttribute('aria-pressed') === 'true'))) fail(`${where}: chip "${lab}" shows no active state after click`);
      if (i > 0 && (await count()) === c0 && !/All/.test(lab)) fail(`${where}: chip "${lab}" does not change the results`);
    }
    const reset = page.locator('#filters .chip[data-val="All"]').first();
    if (await reset.count()) { await reset.click(); await page.waitForTimeout(300); }
  }
}

async function checkQueryView(ctx, fail, where) {
  const page = await ctx.newPage(); page.setDefaultTimeout(8000); page.setDefaultNavigationTimeout(60000);
  await page.goto(BASE + '/?q=postgres', {waitUntil: 'load'});
  await page.waitForSelector('#qview .list .row', {timeout: 30000}).catch(() => {});
  if (!(await page.locator('#qview .row').count())) { fail(`${where}: /?q=postgres shows no results view`); await page.close(); return; }
  const dead = await page.evaluate(() => [...document.querySelectorAll('#qview .pill, #qview .btn, #qview .go')].filter((e) => !e.matches('a[href],button')).map((e) => e.textContent.trim().replace(/\s+/g, ' ').slice(0, 30)));
  if (dead.length) fail(`${where}: search view has non-interactive controls that look clickable: ${dead.join(' | ')}`);
  const rows = () => page.locator('#qview .row').count();
  if (!(await page.locator('#qv-filters').isVisible())) {
    const fb = page.locator('#qview [data-qfilters]');
    if (!(await fb.isVisible())) fail(`${where}: the filters are hidden and there is no Filters button to open them`);
    else {
      await fb.click(); await page.waitForTimeout(200);
      if (!(await page.locator('#qv-filters').isVisible()) || await fb.getAttribute('aria-expanded') !== 'true') fail(`${where}: the Filters button does not open the filters`);
    }
  }
  const n0 = await rows();
  const remote = page.locator('#qview button.pill', {hasText: /^Remote/}).first();
  if (await remote.count()) {
    await remote.click(); await page.waitForTimeout(300);
    const bad = await page.evaluate(() => [...document.querySelectorAll('#qview .row')].filter((r) => !/Remote/.test(r.innerText)).length);
    if (bad) fail(`${where}: Remote filter leaves ${bad} non-remote rows`);
    if (await page.locator('#qview button.pill', {hasText: /^Remote/}).first().getAttribute('aria-pressed') !== 'true') fail(`${where}: Remote pill has no pressed state`);
    await page.locator('#qview button.pill', {hasText: /^Any/}).first().click(); await page.waitForTimeout(300);
    if ((await rows()) !== n0) fail(`${where}: Any does not restore the rows`);
  }
  const more = page.locator('#qview button', {hasText: /^Show \d/}).first();
  if (await more.count()) { await more.scrollIntoViewIfNeeded(); await more.click(); await page.waitForTimeout(400); if ((await rows()) <= n0) fail(`${where}: "Show more" shows no more rows`); }
  await page.close();
}

const summary = {pages: 0, copy: 0, tabs: 0, qtabs: 0, details: 0};
for (const [name, launcher] of [['chromium', chromium], ['webkit', webkit]]) {
  if (process.env.CONTROLS_ENGINE && process.env.CONTROLS_ENGINE !== name) continue;
  const browser = await launcher.launch();
  for (const [w, h] of [[390, 844], [1280, 800]]) for (const theme of ['dark', 'light']) {
    const ctx = await browser.newContext({viewport: {width: w, height: h}, colorScheme: theme, ...(name === 'chromium' ? {permissions: ['clipboard-read', 'clipboard-write']} : {})});
    await ctx.addInitScript((t) => { if (!sessionStorage.getItem('seeded')) { localStorage.setItem('theme', t); sessionStorage.setItem('seeded', '1'); } }, theme);
    await ctx.addInitScript(CLIP_STUB);
    const at = `${name} ${w} ${theme}`;
    for (const pg of PAGES) {
      const page = await ctx.newPage(); page.__engine = name; page.setDefaultTimeout(8000); page.setDefaultNavigationTimeout(60000);
      const where = `${at} ${pg.path}`; const fail = (m) => failures.push(`${at} ${m.startsWith(where) ? m.slice(at.length + 1) : pg.path + ': ' + m}`);
      const res = await page.goto(BASE + pg.path, {waitUntil: 'load'});
      if (!res || (res.status() >= 400 && pg.path !== '/404.html')) { fail(`HTTP ${res && res.status()}`); await page.close(); continue; }
      summary.pages++;
      try {
      // theme switch
      const other = theme === 'dark' ? 'light' : 'dark';
      const tgl = page.locator(`[data-theme-toggle][data-theme-value="${other}"]:visible`).first();
      if (!(await tgl.count()) && !(w === 390)) fail('no visible theme switch');
      if (await tgl.count()) {
        await tgl.click();
        if (await page.evaluate(() => document.documentElement.dataset.theme) !== other) fail(`theme switch does not set ${other}`);
        if (await page.locator(`[data-theme-toggle][data-theme-value="${other}"]`).first().getAttribute('aria-pressed') !== 'true') fail('theme switch aria-pressed not updated');
        await page.locator(`[data-theme-toggle][data-theme-value="${theme}"]:visible`).first().click();
      }
      if (pg.path === '/') {
        await tgl.click().catch(() => {}); await page.reload({waitUntil: 'load'});
        if (await page.evaluate(() => document.documentElement.dataset.theme) !== other) fail('theme choice does not survive a reload');
        await page.locator(`[data-theme-toggle][data-theme-value="${theme}"]:visible`).first().click();
      }
      // menu (mobile) and the search shortcut
      if (w === 390) {
        const btn = page.locator('[data-menu]');
        if (await btn.count()) {
          if (await btn.getAttribute('aria-expanded') !== 'false') fail('menu button has no aria-expanded="false" when closed');
          await btn.click();
          if (!(await page.locator('.hd .nav').isVisible())) fail('menu does not open');
          if (await btn.getAttribute('aria-expanded') !== 'true') fail('menu aria-expanded not "true" when open');
          const links = await page.locator('.hd .nav a:visible').count(); if (links < 4) fail(`open menu shows only ${links} links`);
          await page.keyboard.press('Escape');
          if (await page.locator('.hd .nav').isVisible()) fail('Escape does not close the menu');
          else if (!(await btn.evaluate((b) => b === document.activeElement))) fail('focus does not return to the menu button after Escape');
        } else fail('no menu button at 390');
      }
      if (pg.path !== '/' && pg.path !== '/404.html') {
        await page.keyboard.press('Control+k'); await page.waitForTimeout(500);
        if (!/\/#index$/.test(page.url()) && !(await page.evaluate(() => /^(hq|q)$/.test((document.activeElement || {}).id || '')))) fail('Ctrl+K neither focuses a search box nor goes to the home search');
        if (!/#index/.test(page.url()) === false) { await page.goto(BASE + pg.path, {waitUntil: 'load'}); }
      }
      // hover feedback on a prose link and a chip
      for (const q of ['main p a[href]', 'main a.chip[href]']) {
        const el = page.locator(q).first();
        if (!(await el.count()) || !(await el.isVisible()) || w === 390) continue;
        const look = () => el.evaluate((n) => { const c = getComputedStyle(n); return [c.color, c.backgroundColor, c.borderColor, c.textDecorationLine, c.textDecorationColor, c.textDecorationThickness].join('|'); });
        await page.mouse.move(0, 0); const before = await look();
        await el.hover(); await page.waitForTimeout(250); const after = await look();
        if (before === after) fail(`no hover feedback on ${q}`);
      }
      // copy + install buttons, tabs, quick tabs, disclosures
      let copies = await checkCopyButtons(page, fail, where);
      const t = await checkTabs(page, fail, where); copies += t.copies;
      const qt = await checkQuickTabs(page, fail, where);
      const dd = await checkDisclosures(page, fail, where);
      summary.copy += copies; summary.tabs += t.lists; summary.qtabs += qt; summary.details += dd;
      if (pg.want.copy && copies < pg.want.copy) fail(`expected at least ${pg.want.copy} working Install/Copy buttons, found ${copies}`);
      if (pg.want.tabs && t.lists < 1) fail('expected an install tab list, found none');
      if (pg.want.qtabs && qt < 1) fail('expected a quick-install box, found none');
      if (pg.want.stack && !(await checkStack(page, fail, where))) fail('expected a Build stack form, found none');
      if (pg.want.search) await checkHomeSearchAndChips(page, fail, where);
      if (pg.path.startsWith('/s/')) await checkConfigForm(page, fail, where);
      } catch (e) { fail(`control step crashed: ${String(e.message).split('\n').filter((l) => /Timeout|locator|waiting|element|intercepts|not /.test(l)).slice(0, 4).join(' | ').slice(0, 360)} @ ${(String(e.stack).match(/controls[^:]*\.mjs:(\d+)/) || [])[1]}`); }
      await page.close();
      if (pg.path === '/') for (const f of [checkMovers, checkQueryView]) { try { await f(ctx, fail, where, w); } catch (e) { fail(`${f.name} crashed: ${String(e.message).split('\n')[0].slice(0, 160)}`); } }
    }
    await ctx.close();
  }
  await browser.close();
}
if (server) server.close();
for (const f of [...new Set(failures)]) console.log('FAIL', f);
console.log(`${new Set(failures).size} control failures · ${summary.pages} page loads, ${summary.copy} copy/install clicks, ${summary.tabs} tab lists, ${summary.qtabs} quick-install boxes, ${summary.details} disclosures`);
process.exit(failures.length ? 1 : 0);
