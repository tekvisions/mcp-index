// Ask AI backend: POST /api/ask answers from the registry catalog, through GLM on Fireworks when a key is set.
import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import {createRequire} from 'node:module';
const require = createRequire(import.meta.url);
const ask = require('../api/ask.js');
const realFetch = globalThis.fetch;
let ipN = 0;

async function call(handler, init, path = '/api/ask') {
  const server = http.createServer(handler);
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  try {
    const headers = {'content-type': 'application/json', 'x-forwarded-for': `198.51.100.${(ipN++ % 250) + 1}`};
    const res = await realFetch(`http://127.0.0.1:${server.address().port}${path}`, {headers, ...init});
    const text = await res.text();
    return {status: res.status, body: text ? JSON.parse(text) : null};
  } finally { server.close(); }
}
const post = (body, handler = ask, path) => call(handler, {method: 'POST', body: JSON.stringify(body)}, path);

function withEnv(env, fn) {
  const saved = {};
  for (const k of Object.keys(env)) { saved[k] = process.env[k]; if (env[k] == null) delete process.env[k]; else process.env[k] = env[k]; }
  return Promise.resolve(fn()).finally(() => { for (const k of Object.keys(saved)) { if (saved[k] == null) delete process.env[k]; else process.env[k] = saved[k]; } });
}
function capture() {
  const lines = [];
  const orig = {log: console.log, info: console.info, warn: console.warn};
  console.log = console.info = console.warn = (...a) => lines.push(a.map(String).join(' '));
  return {lines, restore: () => Object.assign(console, orig)};
}

test('answers from the catalog when no key is set, with real server cards and no model claim', async () => {
  await withEnv({FIREWORKS_API_KEY: null}, async () => {
    const out = await post({q: 'github issues and pull requests'});
    assert.equal(out.status, 200);
    assert.equal(out.body.source, 'catalog');
    assert.equal(out.body.model, null);
    assert.ok(typeof out.body.answer === 'string' && out.body.answer.length > 20);
    assert.ok(out.body.picks.length >= 1 && out.body.picks.length <= 3);
    // data.json rows carry no slug; the shipped catalog does, and then the card links to /s/<slug>.
    for (const p of out.body.picks) { assert.ok(p.title || p.name); assert.ok(p.url === null || /^https:\/\/getmcpindex\.com\/s\/[a-z0-9-]+$/.test(p.url)); }
  });
});

test('uses GLM on Fireworks (default US router model, env overrides) and returns its answer with catalog picks', async () => {
  const seen = [];
  globalThis.fetch = async (url, init) => {
    if (String(url).startsWith('http://127.0.0.1')) return realFetch(url, init);
    seen.push({url: String(url), init});
    return new Response(JSON.stringify({choices: [{message: {content: '  Use the GitHub server for issues and pull requests.  '}}]}), {status: 200});
  };
  try {
    await withEnv({FIREWORKS_API_KEY: 'k-test', FIREWORKS_BASE_URL: null, FIREWORKS_MODEL: null}, async () => {
      const out = await post({q: 'github issues and pull requests'});
      assert.equal(out.body.source, 'fireworks');
      assert.equal(out.body.model, 'accounts/fireworks/routers/glm-5p3-flash-us');
      assert.equal(out.body.answer, 'Use the GitHub server for issues and pull requests.');
      assert.ok(out.body.picks.length >= 1);
      assert.equal(seen[0].url, 'https://us.api.fireworks.ai/inference/v1/chat/completions');
      assert.equal(JSON.parse(seen[0].init.body).model, 'accounts/fireworks/routers/glm-5p3-flash-us');
      assert.equal(seen[0].init.headers.authorization, 'Bearer k-test');
    });
    seen.length = 0;
    await withEnv({FIREWORKS_API_KEY: 'k-test', FIREWORKS_BASE_URL: 'https://example.test/v1/', FIREWORKS_MODEL: 'accounts/x/models/y'}, async () => {
      const out = await post({q: 'postgres database access'});
      assert.equal(out.body.model, 'accounts/x/models/y');
      assert.equal(seen[0].url, 'https://example.test/v1/chat/completions');
    });
  } finally { globalThis.fetch = realFetch; }
});

test('a failed or empty model call falls back to the catalog answer', async () => {
  for (const reply of [() => new Response('nope', {status: 500}), () => new Response(JSON.stringify({choices: [{message: {content: ''}}]}), {status: 200}), () => { throw new Error('down'); }]) {
    globalThis.fetch = async (url, init) => String(url).startsWith('http://127.0.0.1') ? realFetch(url, init) : reply();
    try {
      await withEnv({FIREWORKS_API_KEY: 'k-test'}, async () => {
        const out = await post({q: 'browser automation'});
        assert.equal(out.status, 200);
        assert.equal(out.body.source, 'catalog');
        assert.ok(out.body.answer.length > 20);
      });
    } finally { globalThis.fetch = realFetch; }
  }
});

test('validates input: method, length, event names', async () => {
  assert.equal((await call(ask, {method: 'GET'})).status, 405);
  assert.equal((await post({q: 'hi'})).status, 400);
  assert.equal((await post({})).status, 400);
  assert.equal((await post({event: 'selfdestruct'})).status, 400);
});

test('engagement events are accepted and logged without any question text', async () => {
  const cap = capture();
  try {
    for (const event of ['open', 'new_chat']) assert.equal((await post({event})).status, 200);
    await withEnv({FIREWORKS_API_KEY: null}, async () => { await post({q: 'zz-private-phrase about my startup'}); await post({q: 'ab'}); });
  } finally { cap.restore(); }
  const joined = cap.lines.join('\n');
  assert.ok(!joined.includes('zz-private-phrase'), 'question text must never be logged');
  const events = cap.lines.filter((l) => l.startsWith('{')).map((l) => JSON.parse(l)).filter((e) => e.ask_ai);
  const names = events.map((e) => e.event);
  for (const n of ['open', 'new_chat', 'question', 'answer']) assert.ok(names.includes(n), n + ' missing from ' + names);
  assert.ok(names.includes('error'), 'rejected question is logged as an error event');
});
