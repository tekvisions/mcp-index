/**
 * Rendered layout rules from the 2026-12-05 live audit. Fails on the bug
 * classes Niko found: words or numbers glued to labels, default list bullets
 * in footer/nav/cards, step markers outside card padding, table headers not
 * aligned with their columns or with no padding, footer links that look like
 * plain text, emails that are not mailto links, horizontal scroll, visible
 * screen-reader text, black or empty charts, uneven card padding, code that
 * wraps inside a --flag, and listed server rows with no link to the server.
 *
 * Usage: node tests/e2e/layout-rules.mjs <built-site-dir>
 *        LIVE_BASE=https://getmcpindex.com node tests/e2e/layout-rules.mjs   (production, pages sampled from its sitemap)
 */
import {createServer} from 'node:http';
import {readFileSync, existsSync, statSync, readdirSync} from 'node:fs';
import {extname, join, normalize, relative} from 'node:path';
import {chromium, webkit} from 'playwright';

const SITE = process.argv[2];
const TYPES = {html: 'text/html', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml', woff2: 'font/woff2', json: 'application/json'};
function serve(root) {
  const server = createServer((req, res) => {
    let path = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname);
    if (path.endsWith('/')) path += 'index.html';
    const file = normalize(join(root, path));
    if (!file.startsWith(normalize(root)) || !existsSync(file) || statSync(file).isDirectory()) { res.writeHead(404); res.end('missing'); return; }
    res.writeHead(200, {'content-type': TYPES[extname(file).slice(1)] || 'application/octet-stream'}); res.end(readFileSync(file));
  });
  return new Promise((ok) => server.listen(0, '127.0.0.1', () => ok(server)));
}
function pages(root) {
  const out = [];
  const per = {};
  const walk = (d) => {
    for (const f of readdirSync(d).sort()) {
      const p = join(d, f);
      if (statSync(p).isDirectory()) { walk(p); continue; }
      if (!f.endsWith('.html')) continue;
      const rel = '/' + relative(root, p).replace(/index\.html$/, '');
      const sec = rel.split('/')[1] && rel.split('/').length > 2 ? rel.split('/')[1] : '';
      per[sec] = (per[sec] || 0) + 1;
      if (sec && per[sec] > (Number(process.env.LAYOUT_PER_SECTION) || 3)) continue;
      out.push(rel);
    }
  };
  walk(root); return out;
}

const CHECK = () => {
  const out = { glued: [], lists: [], tables: [], plainLinks: [], mailto: [], pad: [], overflow: [], undefinedClasses: [] };
  const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none"; };
  const where = (el) => el.closest("footer") ? "footer" : el.closest("header") ? "header" : el.closest("nav") ? "nav" : "main";
  const sel = (el) => { let s = el.tagName.toLowerCase(); if (el.id) s += "#" + el.id; if (el.className && typeof el.className === "string") s += "." + el.className.trim().split(/\s+/).join("."); const p = el.parentElement; return (p ? (p.tagName.toLowerCase() + (p.className && typeof p.className==="string" ? "." + p.className.trim().split(/\s+/)[0] : "") + " > ") : "") + s; };
  // runtime undefined classes
  const defined = new Set();
  const walkRules = (rules) => { for (const r of rules) { if (r.selectorText) for (const m of r.selectorText.matchAll(/\.(-?[_a-zA-Z][\w-]*)/g)) defined.add(m[1]); if (r.cssRules) walkRules(r.cssRules); } };
  for (const ss of document.styleSheets) { try { walkRules(ss.cssRules); } catch (e) {} }
  const undef = new Map();
  for (const el of document.querySelectorAll("body [class]")) { if (!vis(el)) continue; for (const c of el.classList) if (!defined.has(c)) { if (!undef.has(c)) undef.set(c, { cls: c, count: 0, sample: sel(el), text: (el.innerText || "").trim().slice(0, 60) }); undef.get(c).count++; } }
  out.undefinedClasses = [...undef.values()];
  // glued text: consecutive text nodes in different elements, same line, ~0 gap, no whitespace at boundary
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, { acceptNode: (n) => (n.nodeValue.trim() && n.parentElement && !n.parentElement.closest("script,style,svg,pre,code,textarea,noscript,[aria-hidden=true],.sr,.sr-only") ? 1 : 3) });
  let prev = null; const seenG = new Set();
  while (tw.nextNode()) {
    const n = tw.currentNode; if (!vis(n.parentElement)) { prev = null; continue; }
    if (prev && prev.parentElement !== n.parentElement && !prev.parentElement.closest("mark") && !n.parentElement.closest("mark")) {
      const a = prev.nodeValue, b = n.nodeValue;
      const ca = a[a.length - 1], cb = b[0];
      // text truncated with an ellipsis ends at the ellipsis, not at its last (clipped) character
      // the same holds for a one-line box that clips or scrolls its overflow (install lines fade out under a mask)
      let truncated = false;
      for (let pe = prev.parentElement, k = 0; pe && k < 3 && !truncated; pe = pe.parentElement, k++) { const pcs = getComputedStyle(pe); truncated = (pcs.textOverflow === "ellipsis" || /hidden|auto|scroll|clip/.test(pcs.overflowX)) && pe.scrollWidth > pe.clientWidth + 1; }
      if (!truncated && !/\s/.test(ca) && !/\s/.test(cb) && /[\p{L}\p{N}).%:]/u.test(ca) && /[\p{L}\p{N}(]/u.test(cb)) {
        const ra = document.createRange(); ra.setStart(prev, a.length - 1); ra.setEnd(prev, a.length);
        const rb = document.createRange(); rb.setStart(n, 0); rb.setEnd(n, 1);
        const A = ra.getBoundingClientRect(), B = rb.getBoundingClientRect();
        if (A.width && B.width && Math.abs(A.top - B.top) < 6 && B.left - A.right < 3 && B.left - A.right > -3) {
          const txt = a.trim().slice(-30) + "|" + b.trim().slice(0, 30);
          if (!seenG.has(txt)) { seenG.add(txt); out.glued.push({ txt, gap: +(B.left - A.right).toFixed(1), where: where(n.parentElement), a: sel(prev.parentElement), b: sel(n.parentElement) }); }
        }
      }
    }
    prev = n;
  }
  // lists
  for (const l of document.querySelectorAll("ul,ol")) {
    if (!vis(l)) continue; const cs = getComputedStyle(l); const li = l.querySelector(":scope > li"); if (!li) continue;
    const lcs = getComputedStyle(li); const type = lcs.listStyleType; const shows = type !== "none" && lcs.display === "list-item";
    let anc = l.parentElement, box = null;
    while (anc && anc !== document.body) { const a = getComputedStyle(anc); if ((a.backgroundColor !== "rgba(0, 0, 0, 0)" && a.backgroundColor !== "transparent") || parseFloat(a.borderLeftWidth) > 0) { box = anc; break; } anc = anc.parentElement; }
    let markerOut = null;
    if (shows && lcs.listStylePosition === "outside") {
      const lr = li.getBoundingClientRect(); const fs = parseFloat(lcs.fontSize); const markerLeft = lr.left - fs * (l.tagName === "OL" ? 1.6 : 1.1);
      if (box) { const br = box.getBoundingClientRect(); const bcs = getComputedStyle(box); const inner = br.left + parseFloat(bcs.borderLeftWidth) + parseFloat(bcs.paddingLeft); markerOut = +(inner - markerLeft).toFixed(1); }
      // compare with sibling text alignment
    }
    const sib = [...(l.parentElement ? l.parentElement.children : [])].find((e) => e !== l && /^(P|H2|H3|DIV)$/.test(e.tagName) && vis(e));
    const sibLeft = sib ? sib.getBoundingClientRect().left : null;
    out.lists.push({ sel: sel(l), where: where(l), type: shows ? type : "none", pos: lcs.listStylePosition, padL: cs.paddingLeft, items: l.children.length, liLeft: Math.round(li.getBoundingClientRect().left), sibLeft: sibLeft && Math.round(sibLeft), box: box ? sel(box) : null, markerOutsidePadding: markerOut, uaDefault: shows && cs.paddingLeft === "40px" });
  }
  // tables
  for (const t of document.querySelectorAll("table")) {
    if (!vis(t)) continue; const ths = [...t.querySelectorAll("thead th, tr:first-child th")]; const row = [...t.querySelectorAll("tbody tr")].find((r) => r.querySelector("td"));
    const tds = row ? [...row.children] : []; const issues = [];
    ths.forEach((th, i) => { const td = tds[i]; const a = getComputedStyle(th); if (td) { const b = getComputedStyle(td); if (a.textAlign !== b.textAlign && !(["start","left"].includes(a.textAlign) && ["start","left"].includes(b.textAlign))) issues.push(`col${i + 1} th align ${a.textAlign} vs td ${b.textAlign}`); } const padX = parseFloat(a.paddingLeft) + parseFloat(a.paddingRight); if (padX < 8) issues.push(`col${i + 1} th padX ${padX}`); });
    tds.forEach((td, i) => { const b = getComputedStyle(td); const padX = parseFloat(b.paddingLeft) + parseFloat(b.paddingRight); if (padX < 8) issues.push(`col${i + 1} td padX ${padX}`); });
    const tr = t.getBoundingClientRect(); const pr = t.parentElement.getBoundingClientRect();
    out.tables.push({ sel: sel(t), where: where(t), cols: ths.map((x) => x.innerText.trim()).join(" | ").slice(0, 120), issues, borderCollapse: getComputedStyle(t).borderCollapse, width: Math.round(tr.width), parentWidth: Math.round(pr.width), overflowsParent: tr.width > pr.width + 1 });
  }
  // links that look like plain text
  for (const a of document.querySelectorAll("a[href]")) {
    if (!vis(a) || !a.innerText.trim()) continue; const cs = getComputedStyle(a); const p = getComputedStyle(a.parentElement);
    const looksPlain = cs.color === p.color && !cs.textDecorationLine.includes("underline") && (cs.backgroundColor === "rgba(0, 0, 0, 0)") && parseFloat(cs.borderBottomWidth) === 0 && parseFloat(cs.borderLeftWidth) === 0 && cs.display.startsWith("inline") && parseInt(cs.fontWeight) <= parseInt(p.fontWeight);
    if (looksPlain && !a.closest(".crumbs,.brand,header")) out.plainLinks.push({ text: a.innerText.trim().slice(0, 50), href: a.getAttribute("href").slice(0, 80), where: where(a), sel: sel(a) });
  }
  // emails not mailto
  const body = document.body.innerText; for (const m0 of body.matchAll(/[\w.+-]+@[\w-]+\.[\w.]*\w/g)) { const m = [m0[0]]; const ok = [...document.querySelectorAll('a[href^="mailto:"]')].some((a) => a.innerText.includes(m[0]));
    // publisher text inside a row that is already a link (links cannot nest) is not a contact address
    const tw2 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let bare = false;
    while (tw2.nextNode()) { const n = tw2.currentNode; if (n.data.includes(m[0]) && !n.parentElement.closest('a')) { bare = true; break; } }
    if (!ok && bare) out.mailto.push(m[0]); }
  // card padding
  const seenP = new Set();
  for (const el of document.querySelectorAll("main *, footer *")) {
    const cs = getComputedStyle(el); if (!vis(el)) continue; const bg = cs.backgroundColor !== "rgba(0, 0, 0, 0)"; const bd = parseFloat(cs.borderTopWidth) > 0 && parseFloat(cs.borderLeftWidth) > 0 && parseFloat(cs.borderRightWidth) > 0 && parseFloat(cs.borderBottomWidth) > 0;
    if (!(bg || bd) || ["A","BUTTON","INPUT","CODE","SPAN","I","B","SMALL","TD","TH","TR","TABLE","KBD","PRE","SVG","CANVAS","IMG","SELECT","LABEL"].includes(el.tagName)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 120 || r.height < 40) continue;
    const pads = [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft].map(parseFloat);
    if (Math.max(...pads) - Math.min(...pads) > 1 || Math.max(...pads) === 0) { const k = sel(el); if (seenP.has(k)) continue; seenP.add(k); out.pad.push({ sel: k, pads: pads.join("/"), where: where(el) }); }
  }
  // visible sr-only text
  out.srVisible = [...document.querySelectorAll('.sr,.sr-only,.visually-hidden')].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2; }).map((e) => (e.innerText || '').trim().slice(0, 40));
  // black or empty charts: svg shapes filled pure black, or svgs with no painted shapes
  out.blackCharts = [];
  for (const svg of document.querySelectorAll('main svg')) {
    const r = svg.getBoundingClientRect(); if (r.width < 120 || r.height < 40 || !vis(svg)) continue;
    const shapes = [...svg.querySelectorAll('rect,path,polyline,polygon,circle,line')];
    const painted = shapes.filter((s) => { const cs = getComputedStyle(s); return (cs.fill !== 'none' && cs.fill !== 'rgba(0, 0, 0, 0)') || (cs.stroke !== 'none' && cs.stroke !== 'rgba(0, 0, 0, 0)'); });
    const black = painted.filter((s) => { const cs = getComputedStyle(s); return cs.fill === 'rgb(0, 0, 0)' && s.getBoundingClientRect().width * s.getBoundingClientRect().height > 400; });
    if (!painted.length || black.length) out.blackCharts.push(sel(svg) + (black.length ? ' black fill x' + black.length : ' empty'));
  }
  // unequal card padding
  out.unequalCards = [];
  for (const el of document.querySelectorAll('.card,.d-card')) {
    if (!vis(el)) continue; const cs = getComputedStyle(el);
    const p = [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft].map(parseFloat);
    if (Math.max(...p) - Math.min(...p) > 0.5 && !el.classList.contains('termcard')) out.unequalCards.push(sel(el) + ' ' + p.join('/'));
  }
  out.unequalCards = [...new Set(out.unequalCards)];
  // code that wraps and splits "--" from its flag
  out.splitFlags = [];
  for (const el of document.querySelectorAll('pre, code, .code .tx')) {
    if (!vis(el)) continue; const t = el.firstChild && el.textContent; if (!t || !t.includes('--')) continue;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode; let i = node.nodeValue.indexOf('--');
      while (i >= 0 && i + 3 <= node.nodeValue.length) {
        const rg = document.createRange(); rg.setStart(node, i); rg.setEnd(node, i + 3);
        const rects = [...rg.getClientRects()].filter((x) => x.width > 0);
        if (rects.length > 1 && Math.abs(rects[0].top - rects[rects.length - 1].top) > 4) { out.splitFlags.push(node.nodeValue.slice(Math.max(0, i - 10), i + 14)); break; }
        i = node.nodeValue.indexOf('--', i + 2);
      }
    }
  }
  // listed server rows that do not link to the server page
  // a command box that hides part of the command behind a sideways scroll, including long URL tokens, at 320 and 390
  out.clippedCommands = [];
  for (const el of document.querySelectorAll('pre.code code, pre.code, .code .tx')) {
    if (!vis(el)) continue;
    if (innerWidth > 640) continue; // desktop code blocks may scroll; phones must wrap
    const clip = Math.round(el.scrollWidth - el.clientWidth);
    if (clip > 1) out.clippedCommands.push(sel(el) + ' ' + clip + 'px ' + (el.innerText || '').trim().slice(0, 40));
  }
  // content wider than the viewport that no scroll container holds (overflow-x:clip on html hides the scrollbar, not the clipping)
  out.wide = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect(); if (!(r.width > 0 && r.right > innerWidth + 1) || !vis(el) || el.closest('[aria-hidden=true]')) continue;
    let held = false; for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) if (/auto|hidden|scroll|clip/.test(getComputedStyle(a).overflowX)) { held = true; break; }
    if (!held) { out.wide.push(sel(el) + ' ' + Math.round(r.right) + 'px'); if (out.wide.length > 4) break; }
  }
  out.unlinkedRows = [];
  for (const row of document.querySelectorAll('.rank, .rank-row, ol.used > li, .alts li, .ms-alts li')) {
    if (!vis(row)) continue;
    if (!(row.matches('a[href*="/s/"]') || row.querySelector('a[href*="/s/"]'))) out.unlinkedRows.push(sel(row) + ' ' + (row.innerText || '').trim().slice(0, 40));
  }
  // a disclosure needs a visible cue that it opens: a marker, a ::before/::after glyph, or accent (link) colour
  out.bareSummaries = [];
  for (const sm of document.querySelectorAll('summary')) {
    if (!vis(sm)) continue;
    const cs = getComputedStyle(sm);
    const marker = cs.display === 'list-item' && cs.listStyleType !== 'none';
    const glyph = ['::before', '::after'].some((p) => { const c = getComputedStyle(sm, p).content; return c && c !== 'none' && c !== 'normal' && c !== '""'; });
    const body = getComputedStyle(document.body).color;
    const icon = sm.querySelector('svg');
    if (!marker && !glyph && !icon && cs.color === body) out.bareSummaries.push((sm.innerText || '').trim().slice(0, 40));
  }
  // a status dot must share a line with the label it marks
  out.orphanDots = [];
  for (const dot of document.querySelectorAll('span.d, .health .d, .rec-dot')) {
    if (!vis(dot) || dot.closest('.rec-track')) continue;
    const n = dot.nextSibling; if (!n || n.nodeType !== 3 || !n.data.trim()) continue;
    const rg = document.createRange(); rg.selectNodeContents(n); const first = rg.getClientRects()[0]; if (!first) continue;
    const d = dot.getBoundingClientRect();
    if (d.bottom <= first.top || d.top >= first.bottom) out.orphanDots.push(n.data.trim().slice(0, 40));
  }
  // a block with side padding but no box (background, border, shadow) reads as a stray indent
  out.unboxedInset = [];
  const boxed = (c) => (c.backgroundColor !== 'rgba(0, 0, 0, 0)' && c.backgroundColor !== 'transparent') || c.backgroundImage !== 'none' || parseFloat(c.borderLeftWidth) > 0 || parseFloat(c.borderTopWidth) > 0 || (c.boxShadow && c.boxShadow !== 'none');
  for (const el of document.querySelectorAll('main div, main section, main p')) {
    if (!vis(el) || el.closest('ul,ol,dl,table,pre,blockquote,button,a,form,label')) continue;
    const c = getComputedStyle(el); if (c.display !== 'block' && c.display !== 'flex' && c.display !== 'grid') continue;
    const pl = parseFloat(c.paddingLeft); if (pl < 8 || boxed(c)) continue;
    const sib = [...el.parentElement.children].find((x) => x !== el && x.matches('p,h2,h3') && vis(x));
    if (!sib) continue;
    const sl = sib.getBoundingClientRect().left + parseFloat(getComputedStyle(sib).paddingLeft);
    const el_l = el.getBoundingClientRect().left + pl;
    if (Math.abs(el_l - sl) >= 8) out.unboxedInset.push(sel(el) + ' ' + Math.round(el_l - sl) + 'px');
  }
  // every copy control must be a real button with something to copy
  out.deadCopy = [];
  for (const c of document.querySelectorAll('.copy, .cbtn')) {
    if (!vis(c)) continue;
    if (c.tagName !== 'BUTTON' || !c.closest('[data-copy]')) out.deadCopy.push(sel(c) + (c.tagName !== 'BUTTON' ? ' (not a button)' : ' (no data-copy)'));
  }
  // a JSON or multi-line config must not be shown as a one-line shell command
  out.jsonAsShell = [];
  for (const tx of document.querySelectorAll('.code .tx')) {
    const t = tx.textContent.trim();
    if (vis(tx) && (/^[{\[]/.test(t) || t.includes('\n'))) out.jsonAsShell.push(t.slice(0, 30));
  }
  // rank rows: the count column must line up from row to row (a row with no Install button must not shift it)
  out.rankMisaligned = [];
  for (const list of document.querySelectorAll('.list, .stack, main')) {
    const rows = [...list.querySelectorAll(':scope > .rank')].filter(vis); if (rows.length < 2) continue;
    const rights = rows.map((r) => { const b = r.querySelector('.big'); if (!b) return null; const bb = b.getBoundingClientRect(); return Math.round(innerWidth <= 640 ? bb.left : bb.right); }).filter((x) => x !== null);
    if (rights.length > 1 && Math.max(...rights) - Math.min(...rights) > 1) out.rankMisaligned.push(`count edges differ by ${Math.max(...rights) - Math.min(...rights)}px`);
  }
  // inside a card, list rows must start at the heading's left edge (not indented a second time)
  out.indented = [];
  for (const card of document.querySelectorAll('.d-card, .card')) {
    const h = card.querySelector(':scope > h2, :scope > .d-h, :scope > .sec-h h2'); const nm = card.querySelector('.rows .row .nm, .list .row .nm'); if (!h || !nm || !vis(h) || !vis(nm)) continue;
    const d = Math.round(nm.getBoundingClientRect().left - h.getBoundingClientRect().left);
    if (Math.abs(d) > 2) out.indented.push(`${sel(nm)} starts ${d}px from the heading`);
  }
  // tables inside a card should fill it (not stop short at the prose measure)
  out.shortTables = [];
  for (const t of document.querySelectorAll('main .tp-sec table, main .d-card table')) {
    if (!vis(t)) continue; const c = t.closest('.tp-sec, .d-card'); const cs = getComputedStyle(c);
    const inner = c.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const wrap = t.closest('.tbl-wrap'); const w = (wrap || t).getBoundingClientRect().width;
    if (inner - w > 4) out.shortTables.push(`table ${Math.round(w)}px in a ${Math.round(inner)}px card`);
  }
  // overflow
  const de = document.documentElement; out.hscroll = de.scrollWidth > de.clientWidth + 1; out.sw = de.scrollWidth;
  const seenO = new Set();
  for (const el of document.querySelectorAll("body *")) { const r = el.getBoundingClientRect(); if (!r.width || !vis(el)) continue; if ((r.right > de.clientWidth + 1 || r.left < -1) && !el.closest("pre,.scrollx,.tabs,[class*=scroll],canvas,#amb,.glow")) { let sc = false, a = el.parentElement; while (a) { const o = getComputedStyle(a).overflowX; if (o === "auto" || o === "scroll" || o === "hidden" || o === "clip") { sc = true; break; } a = a.parentElement; } if (!sc) { const k = sel(el); if (!seenO.has(k)) { seenO.add(k); out.overflow.push({ sel: k, right: Math.round(r.right) }); } } } }
  out.overflow = out.overflow.slice(0, 15);
  out.title = document.title; out.h1 = document.querySelector("h1")?.innerText.trim().slice(0, 100); out.theme = de.dataset.theme; out.sh = de.scrollHeight;
  out.links = [...new Set([...document.querySelectorAll("a[href]")].map((a) => a.href).filter((h) => h.startsWith(location.origin)).map((h) => h.split("#")[0]))];
  return out;
};


const LIVE = (process.env.LIVE_BASE || '').replace(/\/$/, '');
async function livePages() {
  const get = async (u) => (await fetch(u)).text();
  let xml = await get(LIVE + '/sitemap.xml'); const locs = (x) => [...x.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  let urls = locs(xml);
  if (/<sitemapindex/.test(xml)) { urls = []; for (const s of locs(xml)) urls.push(...locs(await get(s))); }
  const per = {}, out = ['/', '/best-mcp-servers/', '/contact/', '/about/', '/ai/', '/stats/', '/categories/'];
  for (const u of urls) {
    const path = new URL(u).pathname; const parts = path.split('/'); const sec = parts[1] && parts.length > 2 ? parts[1] : '';
    per[sec] = (per[sec] || 0) + 1;
    if (sec && per[sec] > (Number(process.env.LAYOUT_PER_SECTION) || 3)) continue;
    if (!out.includes(path)) out.push(path);
  }
  return out;
}
const server = LIVE ? null : await serve(SITE);
const base = LIVE || `http://127.0.0.1:${server.address().port}`;
const PAGE_LIST = LIVE ? await livePages() : pages(SITE);
const failures = [];
for (const [name, launcher] of [['chromium', chromium], ['webkit', webkit]]) {
  const browser = await launcher.launch();
  for (const vp of [{w: 390, h: 844, dsf: 2}, {w: 1280, h: 800, dsf: 1}]) for (const theme of ['dark', 'light']) {
    const ctx = await browser.newContext({viewport: {width: vp.w, height: vp.h}, deviceScaleFactor: vp.dsf, colorScheme: theme});
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch (e) {} }, theme);
    const page = await ctx.newPage();
    for (const path of PAGE_LIST) {
      await page.goto(base + path, {waitUntil: 'load'});
      await page.evaluate(() => document.fonts.ready);
      const r = await page.evaluate(CHECK);
      const at = `${path} ${name} ${vp.w} ${theme}`;
      for (const g of r.glued) failures.push(`${at}: glued text "${g.txt}"`);
      for (const l of r.lists) {
        if (l.type !== 'none' && (l.where === 'footer' || l.where === 'nav')) failures.push(`${at}: default ${l.type} bullets in ${l.where} (${l.sel})`);
        if (l.markerOutsidePadding !== null && l.markerOutsidePadding > 0) failures.push(`${at}: list markers hang ${l.markerOutsidePadding}px outside card padding (${l.sel})`);
      }
      for (const t of r.tables) for (const i of t.issues) failures.push(`${at}: table [${t.cols}] ${i}`);
      for (const p of r.plainLinks.filter((x) => x.where === 'footer')) failures.push(`${at}: footer link looks like plain text "${p.text}"`);
      for (const m of r.mailto) failures.push(`${at}: email not rendered as its own mailto link "${m}"`);
      for (const t of r.srVisible) failures.push(`${at}: screen-reader-only text is visible "${t}"`);
      for (const c of r.blackCharts) failures.push(`${at}: chart renders black or empty (${c})`);
      for (const c of r.unequalCards) failures.push(`${at}: card padding is not even (${c})`);
      for (const c of r.splitFlags) failures.push(`${at}: code wraps inside a flag "${c}"`);
      for (const c of r.unlinkedRows) failures.push(`${at}: listed server row has no link to its page (${c})`);
      for (const c of r.bareSummaries) failures.push(`${at}: disclosure has no open/close cue "${c}"`);
      for (const c of r.orphanDots) failures.push(`${at}: status dot sits on its own line above "${c}"`);
      for (const c of r.unboxedInset) failures.push(`${at}: indented with no box around it (${c})`);
      for (const c of r.deadCopy) failures.push(`${at}: copy control does nothing (${c})`);
      for (const c of r.jsonAsShell) failures.push(`${at}: config shown as a shell line "${c}"`);
      for (const c of r.rankMisaligned) failures.push(`${at}: ranking ${c}`);
      for (const c of r.indented) failures.push(`${at}: row indented twice (${c})`);
      for (const c of r.shortTables) failures.push(`${at}: ${c}`);
      for (const c of r.clippedCommands) failures.push(`${at}: command is cut off by overflow (${c})`);
      for (const c of r.wide) failures.push(`${at}: content wider than the viewport (${c})`);
      if (r.hscroll) failures.push(`${at}: horizontal scroll (${r.sw}px)`);
      // keyboard focus: the first 30 tab stops must each show a visible indicator
      await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
      for (let i = 0; i < 30; i++) {
        await page.keyboard.press('Tab');
        const f = await page.evaluate(() => {
          const el = document.activeElement; if (!el || el === document.body) return null;
          const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
          const shows = (c) => (c.outlineStyle !== 'none' && parseFloat(c.outlineWidth) > 0) || (c.boxShadow && c.boxShadow !== 'none');
          // a text field may draw its ring on the field box that wraps it (form/label with :focus-within)
          const box = el.matches('input,textarea,select') ? el.closest('form,label') : null;
          const ring = shows(cs) || (box && shows(getComputedStyle(box)));
          let s = el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : '');
          return {ring, sel: s, text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 30), zero: !r.width || !r.height};
        });
        if (!f) break;
        if (f.zero) failures.push(`${at}: keyboard focus lands on an invisible element (${f.sel})`);
        else if (!f.ring) failures.push(`${at}: no visible focus indicator on ${f.sel} "${f.text}"`);
      }
    }
    await ctx.close();
  }
  await browser.close();
}
/* phones only: command boxes at 320 and 390 must not hide text behind a sideways scroll */
for (const [name, launcher] of [['chromium', chromium], ['webkit', webkit]]) {
  const browser = await launcher.launch();
  for (const w of [320, 390]) for (const theme of ['dark', 'light']) {
    const ctx = await browser.newContext({viewport: {width: w, height: w === 320 ? 568 : 844}, deviceScaleFactor: 2, colorScheme: theme});
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch (e) {} }, theme);
    const page = await ctx.newPage();
    for (const path of PAGE_LIST) {
      await page.goto(base + path, {waitUntil: 'load'});
      await page.evaluate(() => document.fonts.ready);
      const clips = await page.evaluate(() => {
        const vis = (el) => { const r = el.getBoundingClientRect(), cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && !el.closest('[hidden]'); };
        const out = [];
        for (const el of document.querySelectorAll('pre.code code, .code .tx')) {
          if (!vis(el)) continue;
          const clip = Math.round(el.scrollWidth - el.clientWidth);
          if (clip > 1) out.push((el.innerText || '').trim().slice(0, 40) + ' ' + clip + 'px');
        }
        return out;
      });
      for (const c of clips) failures.push(`${path} ${name} ${w} ${theme}: command is cut off by overflow (${c})`);
    }
    await ctx.close();
  }
  await browser.close();
}

if (server) server.close();
const uniq = [...new Set(failures)];
for (const f of uniq.slice(0, 400)) console.log('FAIL', f);
console.log(`${uniq.length} layout rule failures over ${PAGE_LIST.length} pages × 2 browsers × 2 viewports × 2 themes, plus command wrap at 320`);
process.exit(uniq.length ? 1 : 0);
