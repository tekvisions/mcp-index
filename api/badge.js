"use strict";
/* "Listed on getmcpindex" README badge: /badge/listed/<slug>.svg (light) and
   /badge/listed-dark/<slug>.svg (dark). One route, no per-server files: the slug
   must be a server in this build's catalog. Fixed geometry (textLength) so both
   variants render at exactly WIDTH x HEIGHT in any font. */
const lib = require("./lib");

const WIDTH = 150;
const HEIGHT = 20;
const THEMES = {
  light: { bg: "#FFFFFF", line: "#D3D0C6", label: "#4A4944" },
  dark: { bg: "#171514", line: "#3D3833", label: "#BDB5AC" },
};
const BRAND = "#FF6B2C";
const BRAND_INK = "#1A0B03";
let bySlug;

function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function lookup(slug) {
  if (!bySlug) {
    bySlug = new Map();
    for (const s of lib.loadCatalog() || []) if (s && typeof s.slug === "string") bySlug.set(s.slug, s);
  }
  return bySlug.get(slug) || null;
}

function svg(server, theme) {
  const t = THEMES[theme] || THEMES.light;
  const name = "Listed on getmcpindex: " + (server.title || server.name || server.slug);
  const split = 58;
  return '<svg xmlns="http://www.w3.org/2000/svg" width="' + WIDTH + '" height="' + HEIGHT + '" viewBox="0 0 ' + WIDTH + " " + HEIGHT + '" role="img" aria-label="' + esc(name) + '">'
    + "<title>" + esc(name) + "</title>"
    + '<rect x=".5" y=".5" width="' + (WIDTH - 1) + '" height="' + (HEIGHT - 1) + '" rx="4.5" fill="' + t.bg + '" stroke="' + t.line + '"/>'
    + '<path d="M' + split + ' 0H' + (WIDTH - 5) + 'a5 5 0 0 1 5 5v10a5 5 0 0 1-5 5H' + split + 'z" fill="' + BRAND + '"/>'
    + '<path d="M' + (split + 12) + ' 5.5 ' + (split + 8) + ' 14.5" stroke="' + BRAND_INK + '" stroke-width="2" stroke-linecap="round"/>'
    + '<g font-family="Verdana,DejaVu Sans,Geneva,sans-serif" font-size="11">'
    + '<text x="8" y="14" fill="' + t.label + '" textLength="43" lengthAdjust="spacingAndGlyphs">listed on</text>'
    + '<text x="' + (split + 17) + '" y="14" fill="' + BRAND_INK + '" font-weight="700" textLength="68" lengthAdjust="spacingAndGlyphs">getmcpindex</text>'
    + "</g></svg>";
}

function parse(req) {
  let url;
  try { url = new URL(req.url || "/", "https://getmcpindex.com"); } catch (e) { return null; }
  const m = /^\/badge\/listed(-dark)?\/([a-z0-9-]{1,200})\.svg$/.exec(url.pathname);
  if (m) return { slug: m[2], theme: m[1] ? "dark" : "light" };
  const slug = url.searchParams.get("slug") || "";
  if (!/^[a-z0-9-]{1,200}$/.test(slug)) return { slug: null, theme: "light" };
  return { slug, theme: url.searchParams.get("theme") === "dark" ? "dark" : "light" };
}

module.exports = function badge(req, res) {
  if (req.method !== "GET" && req.method !== "HEAD") {
    res.statusCode = 405;
    res.setHeader("allow", "GET, HEAD");
    res.end();
    return;
  }
  const want = parse(req);
  const server = want && want.slug ? lookup(want.slug) : null;
  if (!server) {
    res.statusCode = 404;
    res.setHeader("content-type", "text/plain; charset=utf-8");
    res.setHeader("cache-control", "public, max-age=300, s-maxage=3600");
    res.end(req.method === "HEAD" ? undefined : "This server is not listed in the current getmcpindex snapshot.");
    return;
  }
  const body = svg(server, want.theme);
  res.statusCode = 200;
  res.setHeader("content-type", "image/svg+xml; charset=utf-8");
  res.setHeader("cache-control", "public, max-age=3600, s-maxage=86400, stale-while-revalidate=604800");
  res.setHeader("x-content-type-options", "nosniff");
  res.end(req.method === "HEAD" ? undefined : body);
};
module.exports.svg = svg;
module.exports.WIDTH = WIDTH;
module.exports.HEIGHT = HEIGHT;
