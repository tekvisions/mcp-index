/**
 * Layout and contrast regressions for /s/* detail pages.
 * Run: node tests/e2e/server-detail-a11y.mjs
 *
 * Requires google-chrome and playwright-core (NODE_PATH or node_modules).
 */
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { mkdtemp, writeFile, rm, mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright-core');

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const CHROME = process.env.CHROME_PATH || '/usr/local/bin/google-chrome';

function contrast(fg, bg) {
  const parse = (c) => {
    const m = String(c).match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
    if (!m) return null;
    const lin = (v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    };
    const [r, g, b] = [1, 2, 3].map((i) => lin(Number(m[i])));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const a = parse(fg);
  const b = parse(bg);
  if (a == null || b == null) return null;
  const hi = Math.max(a, b);
  const lo = Math.min(a, b);
  return (hi + 0.05) / (lo + 0.05);
}

function assert(cond, message) {
  if (!cond) {
    const err = new Error(message);
    err.expectedFailure = true;
    throw err;
  }
}

async function generatePage(dir) {
  const script = `
import build_data, pathlib, os
os.chdir(${JSON.stringify(ROOT)})
server = {
    "name": "io.github.upstash/context7",
    "title": "Context7",
    "description": "Up-to-date docs for AI agents",
    "category": "Docs & Knowledge",
    "transport": "Remote",
    "is_new": True,
    "repository": "https://github.com/upstash/context7",
    "website": "https://context7.com",
    "updated_at": "2026-12-03T00:00:00Z",
    "published_at": "2026-11-20T00:00:00Z",
    "version": "1.0.0",
    "health": "active",
    "registries": ["npm"],
    "packages": [{"registryType": "npm", "identifier": "@upstash/context7-mcp", "transport": {"type": "stdio"}}],
    "remotes": [{"type": "streamable-http", "url": "https://mcp.context7.com/mcp",
                 "headers": [{"name": "Authorization", "isRequired": False, "isSecret": True,
                              "description": "API key for authentication"}]}],
    "npm_weekly": 1325440,
    "npm_fetched": "2026-12-02",
    "github": {"stars": 65757, "forks": 3296, "pushed_at": "2026-12-01", "license": "MIT", "fetched": "2026-12-02"},
}
pages = {}
build_data.generate_details({"servers": [server], "generated_date": "2026-12-03"},
    page_sink=lambda slug, body: pages.__setitem__(slug, body.decode()))
path = pathlib.Path(${JSON.stringify(dir)}) / "s" / "io-github-upstash-context7" / "index.html"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(next(iter(pages.values())))
print(path)
`;
  await new Promise((resolve, reject) => {
    const child = spawn('python3', ['-u', '-c', script], { cwd: ROOT, stdio: ['ignore', 'pipe', 'pipe'] });
    let err = '';
    child.stderr.on('data', (d) => { err += d; });
    child.on('exit', (code) => (code === 0 ? resolve() : reject(new Error(err || `generate exited ${code}`))));
  });
  const { symlink } = await import('node:fs/promises');
  for (const name of ['style.css', 'site.js', 'favicon.svg', 'fonts']) {
    await symlink(path.join(ROOT, name), path.join(dir, name));
  }
}

function serve(dir) {
  return new Promise((resolve, reject) => {
    const child = spawn('python3', ['-u', '-m', 'http.server', '0', '--bind', '127.0.0.1'], {
      cwd: dir,
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env, PYTHONUNBUFFERED: '1' },
    });
    let buf = '';
    const onData = (d) => {
      buf += d.toString();
      const m = buf.match(/http:\/\/127\.0\.0\.1:(\d+)/);
      if (m) {
        child.stdout.off('data', onData);
        child.stderr.off('data', onData);
        resolve({ child, port: Number(m[1]) });
      }
    };
    child.stdout.on('data', onData);
    child.stderr.on('data', onData);
    child.on('exit', (code) => reject(new Error(`server exited ${code}: ${buf}`)));
    setTimeout(() => reject(new Error(`server banner timeout: ${buf}`)), 8000);
  });
}

async function measure(page) {
  return page.evaluate(() => {
    const visible = (el) => {
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0;
    };
    const pres = [...document.querySelectorAll('pre')].filter(visible).map((pre) => {
      const panel = pre.parentElement;
      const pr = pre.getBoundingClientRect();
      const pan = panel.getBoundingClientRect();
      const cs = getComputedStyle(pre);
      return {
        text: (pre.innerText || '').replace(/\s+/g, ' ').slice(0, 48),
        right: pr.right,
        panelRight: pan.right,
        maxW: cs.maxWidth,
        overflowX: cs.overflowX,
        box: cs.boxSizing,
      };
    });
    const h1 = document.querySelector('h1');
    const badge = document.querySelector('.new-flag .new, h1 .new:not(.d-move)');
    const h1r = h1.getBoundingClientRect();
    const br = badge.getBoundingClientRect();
    const bcs = getComputedStyle(badge);
    const stats = document.querySelector('.d-stats');
    const scs = getComputedStyle(stats);
    const li = document.querySelector('.decl li');
    let bgEl = li;
    let bg = 'rgba(0, 0, 0, 0)';
    while (bgEl) {
      const c = getComputedStyle(bgEl).backgroundColor;
      if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') { bg = c; break; }
      bgEl = bgEl.parentElement;
    }
    const bodyColor = getComputedStyle(document.body).color;
    const separated = br.top >= h1r.bottom - 1
      ? br.top - h1r.bottom
      : br.left - h1r.left;
    return {
      pres,
      badge: {
        text: badge.textContent.trim(),
        fontSize: parseFloat(bcs.fontSize),
        h1FontSize: parseFloat(getComputedStyle(h1).fontSize),
        radius: parseFloat(bcs.borderTopLeftRadius),
        insideH1: !!badge.closest('h1'),
        separated,
      },
      stats: {
        top: parseFloat(scs.paddingTop),
        right: parseFloat(scs.paddingRight),
        bottom: parseFloat(scs.paddingBottom),
        left: parseFloat(scs.paddingLeft),
      },
      auth: { text: li.innerText.slice(0, 80), color: getComputedStyle(li).color, bg, bodyColor },
    };
  });
}

function check(data, label) {
  const failures = [];
  for (const pre of data.pres) {
    if (pre.right > pre.panelRight + 1) {
      failures.push(`${label} code block overflows its panel (${pre.right.toFixed(0)}px vs ${pre.panelRight.toFixed(0)}px): ${pre.text}`);
    }
    if (pre.maxW === 'none') {
      failures.push(`${label} pre max-width is none (${pre.text})`);
    }
    if (pre.overflowX !== 'auto' && pre.overflowX !== 'scroll') {
      failures.push(`${label} pre overflow-x is ${pre.overflowX}`);
    }
    if (pre.box !== 'border-box') {
      failures.push(`${label} pre box-sizing is ${pre.box}`);
    }
  }
  const b = data.badge;
  if (b.fontSize > 14 || b.fontSize >= b.h1FontSize / 2) {
    failures.push(`${label} "New this week" font-size is ${b.fontSize}px (h1 ${b.h1FontSize}px); expected a compact badge`);
  }
  if (!(b.radius >= 8)) {
    failures.push(`${label} "New this week" is not a pill (border-radius ${b.radius}px)`);
  }
  if (b.separated < 8) {
    failures.push(`${label} "New this week" is not separated from the h1 text (gap ${b.separated.toFixed(1)}px)`);
  }
  const s = data.stats;
  const pads = [s.top, s.right, s.bottom, s.left];
  if (pads.some((v) => v !== pads[0]) || pads[0] < 12) {
    failures.push(`${label} stats padding is not equal on all sides (${s.top} ${s.right} ${s.bottom} ${s.left})`);
  }
  const ratio = contrast(data.auth.color, data.auth.bg);
  if (ratio == null || ratio < 4.5) {
    failures.push(`${label} "${data.auth.text}" contrast is ${ratio} (color ${data.auth.color} on ${data.auth.bg})`);
  }
  if (data.auth.color === data.auth.bodyColor) {
    failures.push(`${label} "${data.auth.text}" uses the body foreground, not a muted metadata token`);
  }
  return failures;
}

const dir = await mkdtemp(path.join(tmpdir(), 'mcp-detail-'));
let server;
let browser;
try {
  await generatePage(dir);
  server = await serve(dir);
  browser = await chromium.launch({
    executablePath: CHROME,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const failures = [];
  for (const [width, height] of [[390, 844], [1280, 800]]) {
    for (const theme of ['dark', 'light']) {
      if (width !== 390 && theme === 'light') {
        // stats padding is a mobile rule; still check code, badge, and dark contrast below
      }
      const page = await browser.newPage({ viewport: { width, height } });
      await page.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch (e) {} }, theme);
      await page.goto(`http://127.0.0.1:${server.port}/s/io-github-upstash-context7/`, { waitUntil: 'domcontentloaded' });
      await page.evaluate((t) => { document.documentElement.dataset.theme = t; }, theme);
      const data = await measure(page);
      const label = `${width}x${height} ${theme}`;
      let found = check(data, label);
      if (width !== 390) {
        found = found.filter((f) => !f.includes('stats padding'));
      }
      if (theme !== 'dark') {
        found = found.filter((f) => !f.includes('contrast'));
      }
      failures.push(...found);
      await page.close();
    }
  }
  if (failures.length) {
    console.error(failures.map((f) => `FAIL ${f}`).join('\n'));
    process.exitCode = 1;
  } else {
    console.log('server detail a11y checks passed');
  }
} finally {
  if (browser) await browser.close();
  if (server) server.child.kill();
  await rm(dir, { recursive: true, force: true });
}
