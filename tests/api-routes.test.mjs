import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';

const repo = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(import.meta.url);
const catalog = [
  {slug: 'playwright', name: 'io.github.microsoft/playwright-mcp', title: 'Playwright', description: 'browser automation', category: 'Browser', transport: 'Local', npm_weekly: 90, pkg: '@playwright/mcp'},
  {slug: 'context7', name: 'io.github.upstash/context7', title: 'Context7', description: 'docs for agents', category: 'Docs', transport: 'Remote', npm_weekly: 40, remotes: ['https://mcp.context7.com/mcp']},
];

function layout() {
  assert.equal(fs.existsSync(path.join(repo, 'api/index.js')), true, 'api/index.js should dispatch search, stack and config');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mcp-api-'));
  for (const [src, name] of [['api/index.js', 'index.js'], ['api/lib.js', 'lib.js'], ['api/search.js', 'search.js'], ['api/ai/stack.js', 'stack.js'], ['api/ai/config.js', 'config.js'], ['api/ask.js', 'ask.js']]) {
    fs.copyFileSync(path.join(repo, src), path.join(dir, name));
  }
  fs.writeFileSync(path.join(dir, 'catalog.json.gz'), zlib.gzipSync(Buffer.from(JSON.stringify(catalog))));
  return dir;
}

function listen(handler) {
  const server = http.createServer(handler);
  return new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(server)));
}

async function hit(server, urlPath, init) {
  const res = await fetch('http://127.0.0.1:' + server.address().port + urlPath, init);
  return {status: res.status, text: await res.text()};
}

async function withHandlers(fn) {
  const previous = process.env.FIREWORKS_API_KEY;
  delete process.env.FIREWORKS_API_KEY;
  const dir = layout();
  const shared = require(path.join(dir, 'index.js'));
  const search = require(path.join(dir, 'search.js'));
  const stack = require(path.join(dir, 'stack.js'));
  const config = require(path.join(dir, 'config.js'));
  const ask = require(path.join(dir, 'ask.js'));
  const servers = {shared: await listen(shared), search: await listen(search), stack: await listen(stack), config: await listen(config), ask: await listen(ask)};
  try {
    await fn(servers);
  } finally {
    await Promise.all(Object.values(servers).map((server) => new Promise((resolve) => server.close(resolve))));
    fs.rmSync(dir, {recursive: true, force: true});
    if (previous === undefined) delete process.env.FIREWORKS_API_KEY;
    else process.env.FIREWORKS_API_KEY = previous;
  }
}

test('GET /api/search matches the search handler, including the rewritten route', async () => {
  await withHandlers(async (servers) => {
    const headers = {'x-forwarded-for': '203.0.113.21'};
    const direct = await hit(servers.search, '/api/search?q=playwright&limit=5', {headers});
    for (const urlPath of ['/api/search?q=playwright&limit=5', '/api?mcp_route=search&q=playwright&limit=5']) {
      const via = await hit(servers.shared, urlPath, {headers});
      assert.equal(via.status, direct.status, urlPath);
      assert.equal(via.text, direct.text, urlPath);
    }
    const body = JSON.parse(direct.text);
    assert.equal(body.total, 1);
    assert.equal(body.servers[0].slug, 'playwright');
    assert.equal(body.servers[0].npm_weekly, 90);
  });
});

test('POST /api/ai/stack matches the stack handler', async () => {
  await withHandlers(async (servers) => {
    const init = {method: 'POST', headers: {'content-type': 'application/json', 'x-forwarded-for': '203.0.113.22'}, body: JSON.stringify({prompt: 'browser automation'})};
    const direct = await hit(servers.stack, '/api/ai/stack', init);
    for (const urlPath of ['/api/ai/stack', '/api?mcp_route=stack']) {
      const via = await hit(servers.shared, urlPath, init);
      assert.equal(via.status, direct.status, urlPath);
      assert.equal(via.text, direct.text, urlPath);
    }
    const body = JSON.parse(direct.text);
    assert.equal(body.source, 'catalog');
    assert.ok(body.picks.some((pick) => pick.slug === 'playwright'));
  });
});

test('POST /api/ai/config matches the config handler', async () => {
  await withHandlers(async (servers) => {
    const headers = {'content-type': 'application/json', 'x-forwarded-for': '203.0.113.23'};
    const init = {method: 'POST', headers, body: JSON.stringify({slug: 'context7', client: 'Cursor', note: 'no keys'})};
    const direct = await hit(servers.config, '/api/ai/config', init);
    for (const urlPath of ['/api/ai/config', '/api?mcp_route=config']) {
      const via = await hit(servers.shared, urlPath, init);
      assert.equal(via.status, direct.status, urlPath);
      assert.equal(via.text, direct.text, urlPath);
    }
    const body = JSON.parse(direct.text);
    assert.equal(body.source, 'catalog');
    assert.match(body.install.command, /https:\/\/mcp\.context7\.com\/mcp/);
    const missing = await hit(servers.shared, '/api/ai/config', {method: 'POST', headers, body: JSON.stringify({slug: 'not-a-server'})});
    const missingDirect = await hit(servers.config, '/api/ai/config', {method: 'POST', headers, body: JSON.stringify({slug: 'not-a-server'})});
    assert.equal(missing.status, 404);
    assert.equal(missing.text, missingDirect.text);
  });
});

test('POST /api/ask matches the ask handler, answers from the catalog and is routed by path and mcp_route', async () => {
  await withHandlers(async (servers) => {
    const init = {method: 'POST', headers: {'content-type': 'application/json', 'x-forwarded-for': '203.0.113.23'}, body: JSON.stringify({q: 'browser automation'})};
    const direct = await hit(servers.ask, '/api/ask', init);
    assert.equal(direct.status, 200, direct.text);
    const body = JSON.parse(direct.text);
    assert.equal(body.source, 'catalog');
    assert.equal(body.picks[0].slug, 'playwright');
    assert.match(body.picks[0].url, /\/s\/playwright$/);
    for (const urlPath of ['/api/ask', '/api?mcp_route=ask']) {
      const via = await hit(servers.shared, urlPath, init);
      assert.equal(via.status, direct.status, urlPath);
      assert.equal(JSON.parse(via.text).picks[0].slug, 'playwright', urlPath);
    }
  });
});
