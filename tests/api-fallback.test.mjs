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

test('stack and config fall back to the catalog when ZAI_API_KEY is unset', async () => {
  const previous = process.env.ZAI_API_KEY;
  delete process.env.ZAI_API_KEY;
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
  if (previous === undefined) delete process.env.ZAI_API_KEY; else process.env.ZAI_API_KEY = previous;
});

test('the helpers rate-limit a noisy client', () => {
  const req = {headers: {'x-forwarded-for': '203.0.113.9'}, socket: {}};
  let blocked = false;
  for (let i = 0; i < 40; i++) blocked = lib.limited(req) || blocked;
  assert.equal(blocked, true);
});
