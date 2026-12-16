import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';

// Server pages ship an empty #badge[data-badge] slot (the packed detail function is near its byte cap);
// site.js builds the README snippets from the page's canonical URL.
const source = readFileSync(new URL('../site.js', import.meta.url), 'utf8');

function boot(doc = {}) {
  const stub = {querySelectorAll: () => [], querySelector: () => null, getElementById: () => null, addEventListener() {}};
  const document = {...stub, ...doc, documentElement: {dataset: {}, classList: {add() {}}}, readyState: 'complete'};
  const window = {document, matchMedia: () => ({matches: false}), addEventListener() {}, dispatchEvent() {}, btoa: (s) => Buffer.from(s, 'binary').toString('base64')};
  window.window = window;
  vm.runInNewContext(source, {window, document, navigator: {}, localStorage: {getItem() {}, setItem() {}}, setTimeout, clearTimeout, setInterval, clearInterval,
    Event: class {}, CustomEvent: class {}, btoa: window.btoa, encodeURIComponent, unescape, JSON});
  return window;
}

test('snippets: absolute badge URL, plain link to the server page', () => {
  const s = boot().gmiBadge.snippets('org-example-alpha');
  assert.equal(s.md, '[![Listed on getmcpindex](https://getmcpindex.com/badge/listed/org-example-alpha.svg)](https://getmcpindex.com/s/org-example-alpha)');
  assert.equal(s.html, '<a href="https://getmcpindex.com/s/org-example-alpha"><img src="https://getmcpindex.com/badge/listed/org-example-alpha.svg" alt="Listed on getmcpindex" width="150" height="20"></a>');
  assert.ok(!/nofollow/.test(s.html));
});

test('render: preview, two copyable snippets, explainer link', () => {
  const html = boot().gmiBadge.render('org-example-alpha');
  assert.match(html, /<img src="\/badge\/listed\/org-example-alpha\.svg"/);
  assert.equal((html.match(/class="copy"/g) || []).length, 2);
  assert.ok(html.includes('data-copy="[![Listed on getmcpindex](https://getmcpindex.com/badge/listed/org-example-alpha.svg)](https://getmcpindex.com/s/org-example-alpha)"'));
  assert.ok(html.includes('data-copy="&lt;a href=&quot;https://getmcpindex.com/s/org-example-alpha&quot;&gt;'));
  assert.ok(html.includes('href="/badge/"'));
});

test('the slot becomes the badge section for the canonical slug, and pages without a slot are untouched', () => {
  let placed = null, removed = null;
  const slot = {parentNode: {replaceChild(a, b) { placed = a; removed = b; }}};
  const canonical = {getAttribute: () => 'https://getmcpindex.com/s/org-example-alpha'};
  const createElement = () => ({attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }});
  boot({createElement, querySelector: (q) => (q === '[data-badge]' ? slot : q === 'link[rel="canonical"]' ? canonical : null)});
  assert.equal(removed, slot);
  assert.equal(placed.id, 'badge');
  assert.equal(placed.className, 'd-card embed');
  assert.match(placed.innerHTML, /<h2 class="d-h" id="badge-h">Add the badge to your README<\/h2>/);
  assert.match(placed.innerHTML, /org-example-alpha\.svg/);
  assert.doesNotThrow(() => boot());
});
