"use strict";
/* Shared helpers for the read-only search API and the GLM helpers.
   Every suggestion is a row from the catalog passed in. No key, a failed
   call, or an unknown slug falls back to that catalog. */
const fs = require("fs");
const path = require("path");
const zlib = require("zlib");

const CLIENTS = ["Claude Code", "Cursor", "Codex", "ChatGPT", "Gemini", "Windsurf"];
const buckets = new Map();

function text(s, n) {
  return String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, n);
}

function clientIp(req) {
  const h = (req && req.headers && (req.headers["x-forwarded-for"] || req.headers["X-Forwarded-For"])) || "";
  const first = String(h).split(",")[0].trim();
  return first || (req && req.socket && req.socket.remoteAddress) || "local";
}

function limited(req) {
  const now = Date.now();
  const ip = clientIp(req || {});
  const fresh = (buckets.get(ip) || []).filter((t) => now - t < 60000);
  if (fresh.length >= 30) return true;
  fresh.push(now);
  buckets.set(ip, fresh);
  if (buckets.size > 5000) buckets.clear();
  return false;
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let n = 0;
    req.on("data", (c) => {
      n += c.length;
      if (n > 4000) { reject(new Error("body")); req.destroy(); return; }
      chunks.push(c);
    });
    req.on("end", () => {
      if (!chunks.length) return resolve({});
      try { resolve(JSON.parse(Buffer.concat(chunks).toString("utf8"))); }
      catch (e) { reject(new Error("json")); }
    });
    req.on("error", reject);
  });
}

let catalogCache;

function loadCatalog() {
  if (catalogCache) return catalogCache;
  const gz = path.join(__dirname, "catalog.json.gz");
  if (fs.existsSync(gz)) catalogCache = JSON.parse(zlib.gunzipSync(fs.readFileSync(gz)).toString("utf8"));
  else {
    const beside = path.join(__dirname, "catalog.json");
    if (fs.existsSync(beside)) catalogCache = JSON.parse(fs.readFileSync(beside, "utf8"));
    else {
      const root = path.join(__dirname, "..", "data.json");
      if (fs.existsSync(root)) catalogCache = JSON.parse(fs.readFileSync(root, "utf8")).servers || [];
      else catalogCache = [];
    }
  }
  return catalogCache;
}

function searchCatalog(catalog, q, limit) {
  q = text(q, 240).toLowerCase();
  if (!q) return { error: "Missing query", status: 400 };
  if (q.length > 200) return { error: "Query too long", status: 400 };
  const terms = q.split(" ").filter(Boolean).slice(0, 8);
  const hits = (catalog || []).filter((s) => {
    const blob = [s.name, s.title, s.description, s.category, s.slug].join(" ").toLowerCase();
    return terms.every((t) => blob.includes(t));
  });
  hits.sort((a, b) => (b.npm_weekly || 0) - (a.npm_weekly || 0) || String(a.name || "").localeCompare(String(b.name || "")));
  const cap = Math.min(50, Math.max(1, Number(limit) || 20));
  return {
    q,
    total: hits.length,
    servers: hits.slice(0, cap).map((s) => ({
      slug: s.slug || null,
      name: s.name || null,
      title: s.title || s.name || null,
      description: text(s.description, 220),
      category: s.category || null,
      transport: s.transport || null,
      npm_weekly: typeof s.npm_weekly === "number" ? s.npm_weekly : null,
      url: s.slug ? "https://getmcpindex.com/s/" + s.slug : null,
    })),
  };
}

function installLine(server) {
  const pkg = server.pkg || (server.pkg_ids && server.pkg_ids.npm) || null;
  const remote = (server.remotes && server.remotes[0]) || null;
  if (server.transport === "Remote" && typeof remote === "string" && remote.startsWith("https://")) {
    const key = String(server.slug || "server").replace(/[^a-z0-9-]/g, "").slice(0, 40) || "server";
    return { kind: "remote", command: "claude mcp add --transport http " + key + " " + remote, note: "Remote URL from the registry entry." };
  }
  if (typeof pkg === "string" && pkg) {
    return { kind: "local", command: "npx -y " + pkg, note: "npm package declared in the registry." };
  }
  return { kind: "unknown", command: null, note: "No package or remote URL in the registry record. Open the server page before connecting." };
}

function card(server) {
  const line = installLine(server);
  return {
    title: server.title || server.name,
    name: server.name,
    slug: server.slug || null,
    category: server.category || null,
    transport: server.transport || null,
    npm_weekly: typeof server.npm_weekly === "number" ? server.npm_weekly : null,
    url: server.slug ? "https://getmcpindex.com/s/" + server.slug : null,
    install: line,
  };
}

function score(server, prompt) {
  const blob = [server.name, server.title, server.description, server.category].join(" ").toLowerCase();
  const words = prompt.toLowerCase().split(/[^a-z0-9+#.]+/).filter((w) => w.length > 2);
  let n = 0;
  words.forEach((w) => { if (blob.includes(w)) n += 1; });
  return n * 10 + Math.log10((server.npm_weekly || 0) + 10);
}

function fallbackStack(catalog, prompt) {
  prompt = text(prompt, 500);
  if (prompt.length < 3) return { error: "Describe what you are building (at least 3 characters).", status: 400 };
  const ranked = (catalog || []).slice().sort((a, b) => score(b, prompt) - score(a, prompt) || String(a.name || "").localeCompare(String(b.name || "")));
  const picks = [];
  const seen = new Set();
  for (const s of ranked) {
    if (picks.length === 3) break;
    const bucket = s.category || s.name;
    if (seen.has(bucket)) continue;
    seen.add(bucket);
    picks.push(card(s));
  }
  return {
    source: "catalog",
    model: null,
    prompt,
    disclaimer: "Picks come only from the official registry snapshot and real install counts. Suggestions can be wrong; check each server page before connecting.",
    picks,
  };
}

function rank(catalog, prompt, n) {
  prompt = text(prompt, 500);
  return (catalog || []).slice().sort((a, b) => score(b, prompt) - score(a, prompt) || String(a.name || "").localeCompare(String(b.name || ""))).slice(0, n || 8);
}

function picksFromSlugs(catalog, slugs) {
  const by = new Map((catalog || []).filter((s) => s.slug).map((s) => [s.slug, s]));
  const picks = [];
  for (const slug of slugs || []) {
    const s = by.get(slug);
    if (!s || picks.some((p) => p.slug === s.slug) || picks.length === 3) continue;
    picks.push(card(s));
  }
  return picks;
}

function fallbackConfig(server, note) {
  if (!server) return { error: "Unknown server", status: 404 };
  const client = text(note && note.client, 40);
  return {
    source: "catalog",
    model: null,
    server: { title: server.title || server.name, name: server.name, slug: server.slug || null, transport: server.transport || null },
    client: CLIENTS.includes(client) ? client : null,
    note: text(note && note.note, 300),
    install: installLine(server),
    disclaimer: "Generated from the registry entry. Not run here; check the server page before connecting.",
  };
}

function send(res, status, body) {
  res.statusCode = status;
  res.setHeader("content-type", "application/json; charset=utf-8");
  res.setHeader("cache-control", "no-store");
  res.end(JSON.stringify(body));
}

async function handle(req, res, run) {
  if (!req || req.method === "OPTIONS") { res.statusCode = 204; res.end(); return; }
  if (limited(req)) return send(res, 429, { error: "Too many requests" });
  try {
    const out = await run(req);
    send(res, out.status || 200, out);
  } catch (e) {
    send(res, 400, { error: "Bad request" });
  }
}

function fireworksModel() {
  return process.env.FIREWORKS_MODEL || "accounts/fireworks/routers/glm-5p3-flash-us";
}

function fireworksBase() {
  return (process.env.FIREWORKS_BASE_URL || "https://us.api.fireworks.ai/inference/v1").replace(/\/+$/, "");
}

async function askGLM(system, user, opts) {
  const key = process.env.FIREWORKS_API_KEY;
  if (!key) {
    console.warn("FIREWORKS_API_KEY is unset; using the catalog fallback");
    return null;
  }
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 12000);
  try {
    const res = await fetch(fireworksBase() + "/chat/completions", {
      method: "POST",
      headers: { authorization: "Bearer " + key, "content-type": "application/json" },
      body: JSON.stringify({
        model: fireworksModel(),
        temperature: 0.2,
        ...(opts && opts.maxTokens ? { max_tokens: opts.maxTokens } : {}),
        messages: [{ role: "system", content: system }, { role: "user", content: user }],
      }),
      signal: ctl.signal,
    });
    if (!res.ok) {
      console.warn("Fireworks request failed (HTTP " + res.status + "); using the catalog fallback");
      return null;
    }
    const data = await res.json();
    return (data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content) || null;
  } catch (e) {
    console.warn("Fireworks request failed (" + ((e && e.name) || "error") + "); using the catalog fallback");
    return null;
  } finally {
    clearTimeout(timer);
  }
}

module.exports = {
  CLIENTS, text, limited, readBody, loadCatalog, searchCatalog, installLine, card,
  fallbackStack, rank, picksFromSlugs, fallbackConfig, send, handle, askGLM, fireworksModel,
};
