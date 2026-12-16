// advertising.js (Dec 16, 2026): every page type, SDK deferred to the first interaction, one request per unit.
// Replaces the home-only advertising.test.mjs and keeps all of its guards (host, private URLs, debug pairs, zero width).
import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
const code = readFileSync(new URL('../advertising.js', import.meta.url), 'utf8');

function fixture(o = {}) {
  const dataset = {host: 'getmcpindex.com', client: 'ca-pub-6925791999163076', ...o.dataset};
  const appended = [], listeners = {}, timers = [], ios = [], ros = [];
  const unit = (width = 300) => ({width, classes: new Set(['ad__unit']), attrs: {},
    classList: {add(c) { this.owner.classes.add(c); }, contains(c) { return this.owner.classes.has(c); }},
    hasAttribute(k) { return k in this.attrs; }, getBoundingClientRect() { return {width: this.width, height: 100}; }});
  const units = (o.units || [300, 300]).map(w => { const u = unit(w); u.classList.owner = u; return u; });
  const button = {hidden: true, addEventListener(n, fn) { this[n] = fn; }};
  const document = {currentScript: {dataset}, readyState: o.readyState || 'complete',
    head: {appendChild: s => appended.push(s)},
    querySelector: s => s === '[data-ad-privacy]' ? button : null,
    querySelectorAll: s => s === '[data-ad-frame] ins[data-ad-slot]' ? units : [],
    createElement: tag => ({tag, attributes: {}, setAttribute(k, v) { this.attributes[k] = v; }})};
  const window = {addEventListener(n, fn) { (listeners[n] ||= []).push(fn); }, removeEventListener(n, fn) { listeners[n] = (listeners[n] || []).filter(f => f !== fn); }};
  if (!o.noIO) window.IntersectionObserver = class { constructor(fn) { this.fn = fn; this.els = []; ios.push(this); } observe(el) { this.els.push(el); } unobserve() {} disconnect() { this.off = true; } };
  if (!o.noRO) window.ResizeObserver = class { constructor(fn) { this.fn = fn; ros.push(this); } observe() {} disconnect() { this.off = true; } };
  const location = {hostname: 'getmcpindex.com', pathname: '/s/chrome-devtools/', search: '', hash: '', ...o.location};
  const setTimeout = (fn, ms) => { timers.push({fn, ms}); return timers.length; };
  const clearTimeout = id => { if (timers[id - 1]) timers[id - 1].fn = () => {}; };
  vm.runInNewContext(code, {window, document, location, URLSearchParams, setTimeout, clearTimeout,
    IntersectionObserver: window.IntersectionObserver, ResizeObserver: window.ResizeObserver});
  const fire = n => (listeners[n] || []).slice().forEach(fn => fn({}));
  const see = (i, yes = true) => { for (const io of ios) io.fn(io.els.filter(e => e === units[i]).map(target => ({target, isIntersecting: yes}))); };
  return {window, document, appended, units, button, timers, fire, see, ios, ros, location, listeners};
}
const sdk = f => f.appended.filter(s => /pagead2\.googlesyndication\.com\/pagead\/js\/adsbygoogle\.js\?client=ca-pub-6925791999163076$/.test(s.src));
const pushes = f => (f.window.adsbygoogle || []).length;

test('nothing loads before the first interaction', () => {
  const f = fixture();
  assert.equal(f.appended.length, 0);
  assert.equal(f.window.adsbygoogle, undefined);
});

test('the first tap, key, touch or scroll loads the SDK once, with personalisation off', () => {
  for (const ev of ['pointerdown', 'keydown', 'touchstart', 'scroll']) {
    const f = fixture();
    f.fire(ev); f.fire(ev); f.fire('pointerdown');
    assert.equal(sdk(f).length, 1, ev);
    assert.equal(f.appended.length, 1, ev);
    assert.equal(sdk(f)[0].async, true);
    assert.equal(sdk(f)[0].crossOrigin, 'anonymous');
    assert.equal(sdk(f)[0].attributes['data-privacy-treatments'], 'disablePersonalization');
  }
});

test('with no interaction the SDK loads 6 s after the page has loaded', () => {
  const f = fixture();
  const t = f.timers.find(x => x.ms === 6000);
  assert.ok(t, 'a 6000 ms timer is armed');
  t.fn();
  assert.equal(sdk(f).length, 1);
  const g = fixture({readyState: 'loading'});
  assert.equal(g.timers.length, 0);
  g.fire('load');
  assert.equal(g.timers.find(x => x.ms === 6000) !== undefined, true);
});

test('each unit is requested once, only near the viewport, and gets the adsbygoogle class only then', () => {
  const f = fixture();
  f.fire('scroll');
  assert.equal(pushes(f), 0);
  assert.equal(f.units[0].classes.has('adsbygoogle'), false);
  f.see(0); f.see(0);
  assert.equal(pushes(f), 1);
  assert.equal(f.units[0].classes.has('adsbygoogle'), true);
  assert.equal(f.units[1].classes.has('adsbygoogle'), false);
  f.see(1);
  assert.equal(pushes(f), 2);
});

test('release gates fail closed: other hosts, private URLs, bad client', () => {
  for (const o of [{location: {hostname: 'mcp-index-git-ads.vercel.app'}}, {location: {search: '?q=postgres'}},
    {location: {search: '?email=someone@example.com'}}, {location: {hash: '#private'}}, {dataset: {client: 'ca-pub-x'}},
    {dataset: {host: ''}}, {location: {search: '?' + 'a=b&'.repeat(200)}}]) {
    const f = fixture(o);
    f.fire('pointerdown'); for (const t of f.timers) t.fn(); f.see(0);
    assert.equal(f.appended.length, 0, JSON.stringify(o));
    assert.equal(f.window.adsbygoogle, undefined, JSON.stringify(o));
  }
});

test('Google consent test parameters load the message only, never a unit', () => {
  for (const type of ['gdpr', 'ccpa', 'usnat', 'usfl']) {
    const f = fixture({location: {search: '?fc=alwaysshow&fctype=' + type}});
    f.fire('pointerdown'); f.see(0);
    assert.equal(sdk(f).length, 1, type);
    assert.equal(pushes(f), 0, type);
  }
  for (const search of ['?fc=private', '?fctype=gdpr', '?fc=alwaysshow&fctype=private', '?fc=alwaysshow&fc=alwaysshow&fctype=gdpr', '?utm_id=x'])
    assert.equal((f => (f.fire('pointerdown'), f.appended.length))(fixture({location: {search}})), 0, search);
});

test('a URL that turns private after load (search typed into the page) is never sent to Google', () => {
  const f = fixture();
  f.fire('pointerdown');
  f.location.search = '?q=private';
  f.see(0);
  assert.equal(pushes(f), 0);
  assert.equal(f.units[0].classes.has('adsbygoogle'), false);
});

test('a zero-width unit waits for layout, then requests once', () => {
  const f = fixture({units: [0]});
  f.fire('pointerdown'); f.see(0);
  assert.equal(pushes(f), 0);
  f.units[0].width = 300;
  for (const ro of f.ros) ro.fn([{target: f.units[0]}]);
  assert.equal(pushes(f), 1);
  for (const ro of f.ros) ro.fn([{target: f.units[0]}]);
  f.see(0);
  assert.equal(pushes(f), 1);
});

test('without IntersectionObserver every laid-out unit is requested once after release', () => {
  const f = fixture({noIO: true});
  f.fire('keydown');
  assert.equal(pushes(f), 2);
});

test('the privacy choices button appears only when Google CMP is ready and opens it', () => {
  const f = fixture();
  assert.equal(f.button.hidden, true);
  let opened = 0;
  f.window.googlefc.showRevocationMessage = () => opened++;
  f.window.googlefc.callbackQueue[0].CONSENT_API_READY();
  assert.equal(f.button.hidden, false);
  f.button.click();
  assert.equal(opened, 1);
});
