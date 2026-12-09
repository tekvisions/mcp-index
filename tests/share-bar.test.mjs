import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';

const source = readFileSync(new URL('../site.js', import.meta.url), 'utf8');

function boot() {
  const stub = {querySelectorAll: () => [], querySelector: () => null, getElementById: () => null, addEventListener() {}};
  const document = {...stub, documentElement: {dataset: {}, classList: {add() {}}}, readyState: 'complete'};
  const window = {document, matchMedia: () => ({matches: false}), addEventListener() {}, dispatchEvent() {}, btoa: (s) => Buffer.from(s, 'binary').toString('base64')};
  window.window = window;
  vm.runInNewContext(source, {window, document, navigator: {}, localStorage: {getItem() {}, setItem() {}}, setTimeout, clearTimeout, setInterval, clearInterval,
    Event: class {}, CustomEvent: class {}, btoa: window.btoa, encodeURIComponent, unescape, JSON});
  return window.gmiShare;
}

test('share links point at each network with the canonical URL and title', () => {
  const l = boot().links('https://getmcpindex.com/s/a-b', 'Playwright MCP');
  const u = encodeURIComponent('https://getmcpindex.com/s/a-b'), t = encodeURIComponent('Playwright MCP');
  assert.equal(l.x, `https://x.com/intent/post?url=${u}&text=${t}`);
  assert.equal(l.linkedin, `https://www.linkedin.com/sharing/share-offsite/?url=${u}`);
  assert.equal(l.reddit, `https://www.reddit.com/submit?url=${u}&title=${t}`);
  assert.equal(l.hn, `https://news.ycombinator.com/submitlink?u=${u}&t=${t}`);
  assert.equal(l.facebook, `https://www.facebook.com/sharer/sharer.php?u=${u}`);
  assert.equal(l.email, `mailto:?subject=${t}&body=${u}`);
});

test('VS Code line uses code --add-mcp with the same declaration', () => {
  const g = boot();
  const local = {mcpServers: {pw: {command: 'npx', args: ['-y', '@playwright/mcp'], env: {KEY: '<KEY>'}}}};
  assert.equal(g.vscodeLine(JSON.stringify(local)), `code --add-mcp '{"name":"pw","command":"npx","args":["-y","@playwright/mcp"],"env":{"KEY":"<KEY>"}}'`);
  const http = {mcpServers: {acme: {url: 'https://mcp.acme.com/mcp', headers: {'X-Api-Key': '<X-Api-Key>'}}}};
  assert.equal(g.vscodeLine(JSON.stringify(http)), `code --add-mcp '{"name":"acme","type":"http","url":"https://mcp.acme.com/mcp","headers":{"X-Api-Key":"<X-Api-Key>"}}'`);
  const sse = {mcpServers: {acme: {url: 'https://mcp.acme.com/sse'}}};
  assert.equal(g.vscodeLine(JSON.stringify(sse)), `code --add-mcp '{"name":"acme","type":"sse","url":"https://mcp.acme.com/sse"}'`);
  assert.equal(g.vscodeLine(`{"mcpServers":{"x":{"command":"it's"}}}`), null); // a quote would break the shell line
});

test('one-click links are built from the Cursor JSON', () => {
  const cfg = {mcpServers: {pw: {command: 'npx', args: ['-y', '@playwright/mcp']}}};
  const o = boot().oneClick(JSON.stringify(cfg, null, 2));
  const cursor = new URL(o.cursor);
  assert.equal(cursor.origin + cursor.pathname, 'https://cursor.com/en/install-mcp');
  assert.equal(cursor.searchParams.get('name'), 'pw');
  assert.deepEqual(JSON.parse(Buffer.from(cursor.searchParams.get('config'), 'base64').toString()), cfg.mcpServers.pw);
  const v = new URL(o.vscode);
  assert.equal(v.origin + v.pathname, 'https://insiders.vscode.dev/redirect');
  const inner = v.searchParams.get('url');
  assert.ok(inner.startsWith('vscode:mcp/install?'));
  assert.deepEqual(JSON.parse(decodeURIComponent(inner.slice('vscode:mcp/install?'.length))), {name: 'pw', command: 'npx', args: ['-y', '@playwright/mcp']});
});

test('one-click and VS Code return null on anything that is not a usable config', () => {
  assert.equal(boot().oneClick('Settings → MCP servers'), null);
  assert.equal(boot().vscodeLine('{"mcpServers":{}}'), null);
});
