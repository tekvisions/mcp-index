/**
 * Rendered layout rules from the 2026-12-05 live audit. Fails on the bug
 * classes Niko found: words or numbers glued to labels, default list bullets
 * in footer/nav/cards, step markers outside card padding, table headers not
 * aligned with their columns or with no padding, footer links that look like
 * plain text, emails that are not mailto links, and horizontal scroll.
 *
 * Usage: node tests/e2e/layout-rules.mjs <built-site-dir>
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
  const walk = (d) => { for (const f of readdirSync(d)) { const p = join(d, f); if (statSync(p).isDirectory()) { if (f !== 's' || out.filter((x) => x.startsWith('/s/')).length < 1) walk(p); } else if (f.endsWith('.html')) out.push('/' + relative(root, p).replace(/index\.html$/, '')); } };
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
    if (prev && prev.parentElement !== n.parentElement) {
      const a = prev.nodeValue, b = n.nodeValue;
      const ca = a[a.length - 1], cb = b[0];
      if (!/\s/.test(ca) && !/\s/.test(cb) && /[\p{L}\p{N}).%:]/u.test(ca) && /[\p{L}\p{N}(]/u.test(cb)) {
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
  const body = document.body.innerText; for (const m of body.matchAll(/[\w.+-]+@[\w-]+\.[\w.]+/g)) { const ok = [...document.querySelectorAll('a[href^="mailto:"]')].some((a) => a.innerText.includes(m[0])); if (!ok) out.mailto.push(m[0]); }
  // card padding
  const seenP = new Set();
  for (const el of document.querySelectorAll("main *, footer *")) {
    const cs = getComputedStyle(el); if (!vis(el)) continue; const bg = cs.backgroundColor !== "rgba(0, 0, 0, 0)"; const bd = parseFloat(cs.borderTopWidth) > 0 && parseFloat(cs.borderLeftWidth) > 0 && parseFloat(cs.borderRightWidth) > 0 && parseFloat(cs.borderBottomWidth) > 0;
    if (!(bg || bd) || ["A","BUTTON","INPUT","CODE","SPAN","I","B","SMALL","TD","TH","TR","TABLE","KBD","PRE","SVG","CANVAS","IMG","SELECT","LABEL"].includes(el.tagName)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 120 || r.height < 40) continue;
    const pads = [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft].map(parseFloat);
    if (Math.max(...pads) - Math.min(...pads) > 1 || Math.max(...pads) === 0) { const k = sel(el); if (seenP.has(k)) continue; seenP.add(k); out.pad.push({ sel: k, pads: pads.join("/"), where: where(el) }); }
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


const server = await serve(SITE);
const base = `http://127.0.0.1:${server.address().port}`;
const failures = [];
for (const [name, launcher] of [['chromium', chromium], ['webkit', webkit]]) {
  const browser = await launcher.launch();
  for (const vp of [{w: 390, h: 844, dsf: 2}, {w: 1280, h: 800, dsf: 1}]) for (const theme of ['dark', 'light']) {
    const ctx = await browser.newContext({viewport: {width: vp.w, height: vp.h}, deviceScaleFactor: vp.dsf, colorScheme: theme});
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch (e) {} }, theme);
    const page = await ctx.newPage();
    for (const path of pages(SITE)) {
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
      if (r.hscroll) failures.push(`${at}: horizontal scroll (${r.sw}px)`);
    }
    await ctx.close();
  }
  await browser.close();
}
server.close();
const uniq = [...new Set(failures)];
for (const f of uniq.slice(0, 400)) console.log('FAIL', f);
console.log(`${uniq.length} layout rule failures`);
process.exit(uniq.length ? 1 : 0);
