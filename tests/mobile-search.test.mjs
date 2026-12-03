import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';
import {readFileSync} from 'node:fs';

const source = readFileSync(new URL('../app.js', import.meta.url), 'utf8');

function sha256(text) {
  return webcrypto.subtle.digest('SHA-256', new TextEncoder().encode(text)).then((buf) =>
    [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join(''));
}

function boot(href, raw) {
  const nodes = new Map();
  const listeners = [];
  const element = (id) => {
    if (!nodes.has(id)) nodes.set(id, {
      id,
      innerHTML: id === 'rows' ? '<a class="row" href="/s/x">kept</a>' : '',
      textContent: '',
      value: '',
      hidden: false,
      style: {},
      dataset: {},
      children: [],
      classList: {add() {}, remove() {}, toggle() {}, contains() { return false; }},
      setAttribute() {},
      getAttribute() { return null; },
      addEventListener(type, fn) { listeners.push([id, type, fn]); (this._l = this._l || []).push([type, fn]); },
      dispatchEvent(ev) { (this._l || []).filter((pair) => pair[0] === ev.type).forEach((pair) => pair[1](ev)); },
      querySelector() { return null; },
      querySelectorAll() { return []; },
      focus() {},
    });
    return nodes.get(id);
  };
  element('q');
  element('count');
  element('rows');
  element('clear');
  const root = element('html');
  root.classList = {
    _s: new Set(),
    add(c) { this._s.add(c); },
    remove(c) { this._s.delete(c); },
    toggle(c, on) {
      const next = on === undefined ? !this._s.has(c) : !!on;
      if (next) this._s.add(c); else this._s.delete(c);
      return next;
    },
    contains(c) { return this._s.has(c); },
  };
  root.dataset = {};
  const document = {
    getElementById: element,
    querySelector: element,
    querySelectorAll: () => [],
    documentElement: root,
    body: element('body'),
    head: {appendChild() {}},
    addEventListener(type, fn) { listeners.push(['document', type, fn]); },
    createElement() { return element('created'); },
  };
  const calls = [];
  let pending;
  const fetch = (url, opts) => {
    calls.push([url, opts]);
    return new Promise((resolve) => {
      pending = () => resolve({ok: true, text: async () => raw});
    });
  };
  const window = {scrollY: 0, addEventListener() {}, matchMedia: () => ({matches: false}), crypto: webcrypto};
  vm.runInNewContext(source, {
    window, document, fetch, localStorage: {getItem: () => null, setItem() {}},
    URL, URLSearchParams, location: {href}, console, TextEncoder, history: {replaceState() {}},
  });
  return {root, nodes, calls, release: () => pending && pending()};
}

const DATA = JSON.stringify({
  generated_at: '2026-12-03T00:00:00Z',
  server_count: 2,
  new_this_week: 0,
  active_count: 2,
  categories: ['Databases', 'Files'],
  category_counts: {Databases: 1, Files: 1},
  servers: [
    {name: 'io.github.x/postgres', title: 'Postgres', description: 'sql database', category: 'Databases', transport: 'Local', health: 'active', updated_days: 1, slug: 'postgres'},
    {name: 'io.github.x/files', title: 'Files', description: 'file tools', category: 'Files', transport: 'Local', health: 'active', updated_days: 2, slug: 'files'},
  ],
});

test('typing a query collapses the mobile pill cloud and shows the filtered count', async () => {
  const hash = await sha256(DATA);
  const page = boot('https://getmcpindex.com/', DATA);
  page.root.dataset.snapshotSha256 = hash;
  const q = page.nodes.get('q');
  q.value = 'postgres';
  q.dispatchEvent({type: 'input'});
  assert.equal(page.root.classList.contains('is-searching'), true);
  assert.match(page.nodes.get('count').textContent, /Searching/);
  assert.equal(page.nodes.get('rows').innerHTML.includes('href="/s/x"'), false);
  assert.equal(page.calls.length, 1);
  page.release();
  for (let i = 0; i < 40 && !page.nodes.get('count').innerHTML.includes('matching'); i++) {
    await new Promise((resolve) => setTimeout(resolve, 5));
  }
  assert.equal(page.root.classList.contains('is-searching'), true);
  assert.match(page.nodes.get('count').innerHTML, /<b>1<\/b> of <b>1<\/b> matching/);
  assert.match(page.nodes.get('rows').innerHTML, /Postgres/);
  assert.doesNotMatch(page.nodes.get('rows').innerHTML, /Files/);
  q.value = '';
  const clear = page.nodes.get('clear');
  const click = (clear._l || []).find((pair) => pair[0] === 'click');
  assert.ok(click, 'clear control is wired');
  click[1]();
  assert.equal(page.root.classList.contains('is-searching'), false);
});
