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
  {slug: 'playwright', name: 'io.github.microsoft/playwright-mcp', title: 'Playwright <MCP> & "co"', transport: 'Local'},
  {slug: 'context7', name: 'io.github.upstash/context7', title: 'Context7', transport: 'Remote'},
];

function layout() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mcp-badge-'));
  for (const [src, name] of [['api/index.js', 'index.js'], ['api/lib.js', 'lib.js'], ['api/search.js', 'search.js'], ['api/ai/stack.js', 'stack.js'], ['api/ai/config.js', 'config.js'], ['api/badge.js', 'badge.js']]) {
    fs.writeFileSync(path.join(dir, name), fs.readFileSync(path.join(repo, src), 'utf8').replace('require("../lib")', 'require("./lib")'));
  }
  fs.writeFileSync(path.join(dir, 'catalog.json.gz'), zlib.gzipSync(Buffer.from(JSON.stringify(catalog))));
  return dir;
}

async function withServer(fn) {
  const dir = layout();
  const handler = require(path.join(dir, 'index.js'));
  const server = http.createServer(handler);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const base = 'http://127.0.0.1:' + server.address().port;
  try { await fn(base); } finally { await new Promise((r) => server.close(r)); fs.rmSync(dir, {recursive: true, force: true}); }
}

test('listed badge: SVG, cacheable, accessible, escaped', async () => {
  await withServer(async (base) => {
    const res = await fetch(base + '/badge/listed/playwright.svg');
    assert.equal(res.status, 200);
    assert.match(res.headers.get('content-type'), /^image\/svg\+xml/);
    assert.match(res.headers.get('cache-control'), /public/);
    assert.match(res.headers.get('cache-control'), /s-maxage=\d+/);
    const svg = await res.text();
    assert.match(svg, /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg"/);
    assert.match(svg, /role="img"/);
    assert.match(svg, /getmcpindex/);
    assert.match(svg, /listed on/);
    assert.ok(svg.includes('Playwright &lt;MCP&gt; &amp; &quot;co&quot;'), 'title is escaped into the accessible name');
    assert.ok(!svg.includes('<MCP>'));
    assert.ok(!/<script|onload|href=/i.test(svg), 'no script or links inside the image');
    assert.ok(Buffer.byteLength(svg) < 2048, 'badge stays tiny');
  });
});

test('dark variant differs and the rewritten query form matches the path form', async () => {
  await withServer(async (base) => {
    const light = await (await fetch(base + '/badge/listed/context7.svg')).text();
    const dark = await (await fetch(base + '/badge/listed-dark/context7.svg')).text();
    assert.notEqual(light, dark);
    const viaQuery = await (await fetch(base + '/api?mcp_route=badge&slug=context7&theme=dark')).text();
    assert.equal(viaQuery, dark);
    const viaQueryLight = await (await fetch(base + '/api?mcp_route=badge&slug=context7')).text();
    assert.equal(viaQueryLight, light);
    const w = (s) => Number(/width="(\d+)"/.exec(s)[1]);
    assert.equal(w(light), w(dark), 'both variants are the same size so snippets can declare width and height');
  });
});

test('unknown or malformed slugs are 404 and HEAD has no body', async () => {
  await withServer(async (base) => {
    assert.equal((await fetch(base + '/badge/listed/nope.svg')).status, 404);
    assert.equal((await fetch(base + '/api?mcp_route=badge&slug=../etc')).status, 404);
    const head = await fetch(base + '/badge/listed/playwright.svg', {method: 'HEAD'});
    assert.equal(head.status, 200);
    assert.equal(await head.text(), '');
    assert.equal((await fetch(base + '/badge/listed/playwright.svg', {method: 'POST'})).status, 405);
  });
});
