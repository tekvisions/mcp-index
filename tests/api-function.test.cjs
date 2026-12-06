'use strict';
// Each shipped API route must answer exactly as its handler does.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const zlib = require('node:zlib');

const dir = process.argv[2];
const shared = require(path.join(dir, 'index.js'));
const handlers = {
  search: require(path.join(dir, 'search.js')),
  stack: require(path.join(dir, 'stack.js')),
  config: require(path.join(dir, 'config.js')),
  ask: require(path.join(dir, 'ask.js')),
};

function catalog() {
  const gz = path.join(dir, 'catalog.json.gz');
  const plain = path.join(dir, 'catalog.json');
  if (fs.existsSync(gz)) return JSON.parse(zlib.gunzipSync(fs.readFileSync(gz)).toString('utf8'));
  return JSON.parse(fs.readFileSync(plain, 'utf8'));
}

function listen(handler) {
  const server = http.createServer(handler);
  return new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(server)));
}

async function hit(server, urlPath, init) {
  const base = 'http://127.0.0.1:' + server.address().port;
  const res = await fetch(base + urlPath, init);
  return {status: res.status, type: res.headers.get('content-type'), text: await res.text()};
}

(async () => {
  delete process.env.FIREWORKS_API_KEY;
  const rows = catalog();
  assert.ok(rows.length >= 1, 'shipped catalog is empty');
  const slug = rows[0].slug;
  assert.equal(typeof slug, 'string');
  const sharedServer = await listen(shared);
  const direct = {};
  try {
    for (const name of Object.keys(handlers)) direct[name] = await listen(handlers[name]);
    const headers = {'content-type': 'application/json', 'x-forwarded-for': '203.0.113.40'};
    const cases = [
      ['search', '/api/search?q=' + encodeURIComponent(slug) + '&limit=5', {headers}],
      ['search', '/api?mcp_route=search&q=' + encodeURIComponent(slug) + '&limit=5', {headers}],
      ['stack', '/api/ai/stack', {method: 'POST', headers, body: JSON.stringify({prompt: rows[0].description || slug})}],
      ['stack', '/api?mcp_route=stack', {method: 'POST', headers, body: JSON.stringify({prompt: rows[0].description || slug})}],
      ['config', '/api/ai/config', {method: 'POST', headers, body: JSON.stringify({slug, client: 'Cursor'})}],
      ['config', '/api?mcp_route=config', {method: 'POST', headers, body: JSON.stringify({slug, client: 'Cursor'})}],
      ['ask', '/api/ask', {method: 'POST', headers, body: JSON.stringify({q: rows[0].description || slug})}],
      ['ask', '/api?mcp_route=ask', {method: 'POST', headers, body: JSON.stringify({q: rows[0].description || slug})}],
    ];
    for (const [name, urlPath, init] of cases) {
      const viaShared = await hit(sharedServer, urlPath, init);
      const viaHandler = await hit(direct[name], name === 'search' ? '/api/search?q=' + encodeURIComponent(slug) + '&limit=5' : (name === 'stack' ? '/api/ai/stack' : name === 'ask' ? '/api/ask' : '/api/ai/config'), init);
      assert.equal(viaShared.status, viaHandler.status, name + ' ' + urlPath);
      assert.equal(viaShared.text, viaHandler.text, name + ' ' + urlPath);
      assert.match(viaShared.type || '', /application\/json/);
      assert.equal(viaShared.status, 200, viaShared.text);
      if (name !== 'ask') assert.ok(viaShared.text.includes(slug), name);
      else assert.ok(JSON.parse(viaShared.text).answer.length > 20, name);
    }
  } finally {
    await Promise.all([sharedServer, ...Object.values(direct)].map((server) => new Promise((resolve) => server.close(resolve))));
  }
  console.log('Shipped API routes match their handlers');
})().catch((err) => { console.error(err); process.exitCode = 1; });
