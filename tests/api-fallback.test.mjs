import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
const lib = require('../api/lib.js');

const catalog = [
  {slug: 'playwright', name: 'io.github.microsoft/playwright-mcp', title: 'Playwright', description: 'browser automation', category: 'Browser', transport: 'Local', npm_weekly: 90, pkg: '@playwright/mcp'},
  {slug: 'context7', name: 'io.github.upstash/context7', title: 'Context7', description: 'docs for agents', category: 'Docs', transport: 'Remote', npm_weekly: 40, remotes: ['https://mcp.context7.com/mcp']},
  {slug: 'quiet', name: 'com.example/quiet', title: 'Quiet', description: 'no package', category: 'Other', transport: 'Local'},
];

test('search rejects an empty query and returns catalog matches', () => {
  assert.equal(lib.searchCatalog(catalog, '  ').status, 400);
  const hit = lib.searchCatalog(catalog, 'playwright', 10);
  assert.equal(hit.total, 1);
  assert.equal(hit.servers[0].slug, 'playwright');
  assert.equal(hit.servers[0].npm_weekly, 90);
});

test('stack and config fall back to the catalog when FIREWORKS_API_KEY is unset', async () => {
  const previous = process.env.FIREWORKS_API_KEY;
  delete process.env.FIREWORKS_API_KEY;
  assert.equal(await lib.askGLM('system', 'user'), null);
  const stack = lib.fallbackStack(catalog, 'browser docs for agents');
  assert.equal(stack.source, 'catalog');
  assert.equal(stack.model, null);
  assert.ok(stack.picks.length >= 1);
  assert.ok(stack.picks.every((p) => catalog.some((s) => s.slug === p.slug)));
  assert.equal(lib.fallbackStack(catalog, 'x').status, 400);
  const remote = lib.fallbackConfig(catalog[1], {client: 'Cursor', note: 'no keys'});
  assert.match(remote.install.command, /https:\/\/mcp\.context7\.com\/mcp/);
  const quiet = lib.fallbackConfig(catalog[2], {});
  assert.equal(quiet.install.command, null);
  assert.match(quiet.install.note, /does not invent|No package/i);
  assert.equal(lib.fallbackConfig(null, {}).status, 404);
  const unknown = lib.picksFromSlugs(catalog, ['not-a-real-server', 'playwright']);
  assert.deepEqual(unknown.map((p) => p.slug), ['playwright']);
  if (previous === undefined) delete process.env.FIREWORKS_API_KEY; else process.env.FIREWORKS_API_KEY = previous;
});

test('askGLM calls Fireworks chat completions and honors base and model overrides', async () => {
  const saved = {
    key: process.env.FIREWORKS_API_KEY,
    base: process.env.FIREWORKS_BASE_URL,
    model: process.env.FIREWORKS_MODEL,
  };
  const real = global.fetch;
  const calls = [];
  global.fetch = async (url, opts) => {
    calls.push({url, opts});
    return {ok: true, json: async () => ({choices: [{message: {content: '{"slugs":["playwright"]}'}}]})};
  };
  try {
    delete process.env.FIREWORKS_BASE_URL;
    delete process.env.FIREWORKS_MODEL;
    process.env.FIREWORKS_API_KEY = 'fw-test';
    assert.equal(await lib.askGLM('sys', 'user'), '{"slugs":["playwright"]}');
    assert.equal(calls[0].url, 'https://us.api.fireworks.ai/inference/v1/chat/completions');
    assert.equal(calls[0].opts.headers.authorization, 'Bearer fw-test');
    assert.equal(JSON.parse(calls[0].opts.body).model, 'accounts/fireworks/routers/glm-5p3-flash-us');
    process.env.FIREWORKS_BASE_URL = 'https://api.fireworks.ai/inference/v1/';
    process.env.FIREWORKS_MODEL = 'accounts/fireworks/routers/deepseek-v4p1-flash-1017-us';
    await lib.askGLM('sys', 'user');
    assert.equal(calls[1].url, 'https://api.fireworks.ai/inference/v1/chat/completions');
    assert.equal(JSON.parse(calls[1].opts.body).model, 'accounts/fireworks/routers/deepseek-v4p1-flash-1017-us');
    global.fetch = async () => { throw new Error('timeout'); };
    assert.equal(await lib.askGLM('sys', 'user'), null);
    global.fetch = async () => ({ok: false, json: async () => ({})});
    assert.equal(await lib.askGLM('sys', 'user'), null);
  } finally {
    global.fetch = real;
    for (const [name, value] of [['FIREWORKS_API_KEY', saved.key], ['FIREWORKS_BASE_URL', saved.base], ['FIREWORKS_MODEL', saved.model]]) {
      if (value === undefined) delete process.env[name]; else process.env[name] = value;
    }
  }
});

test('a missing Fireworks key logs a warning and still falls back', async () => {
  const previous = process.env.FIREWORKS_API_KEY;
  delete process.env.FIREWORKS_API_KEY;
  const warnings = [];
  const orig = console.warn;
  console.warn = (...args) => warnings.push(args.join(' '));
  try {
    assert.equal(await lib.askGLM('system', 'user'), null);
    assert.match(warnings.join('\n'), /FIREWORKS_API_KEY is unset/);
    assert.doesNotMatch(warnings.join('\n'), /Bearer|fw-/);
  } finally {
    console.warn = orig;
    if (previous === undefined) delete process.env.FIREWORKS_API_KEY;
    else process.env.FIREWORKS_API_KEY = previous;
  }
});

test('a failed Fireworks call logs a warning without the key', async () => {
  const saved = process.env.FIREWORKS_API_KEY;
  process.env.FIREWORKS_API_KEY = 'fw-secret-value';
  const real = global.fetch;
  const warnings = [];
  const orig = console.warn;
  console.warn = (...args) => warnings.push(args.join(' '));
  global.fetch = async () => { throw new Error('timeout talking to fw-secret-value'); };
  try {
    assert.equal(await lib.askGLM('system', 'user'), null);
    const text = warnings.join('\n');
    assert.match(text, /catalog fallback/);
    assert.doesNotMatch(text, /fw-secret-value/);
  } finally {
    global.fetch = real;
    console.warn = orig;
    if (saved === undefined) delete process.env.FIREWORKS_API_KEY;
    else process.env.FIREWORKS_API_KEY = saved;
  }
});

test('the helpers rate-limit a noisy client', () => {
  const req = {headers: {'x-forwarded-for': '203.0.113.9'}, socket: {}};
  let blocked = false;
  for (let i = 0; i < 40; i++) blocked = lib.limited(req) || blocked;
  assert.equal(blocked, true);
});
