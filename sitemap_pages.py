"""Demand-ordered sitemap index.

Small releases stay one urlset, which is what the publication tests read.
Past the chunk size, sitemap.xml becomes an index and the server URLs are
split so a full 35k catalog stays inside a single build.
"""
import html
from pathlib import Path

SITE = "https://getmcpindex.com"
CHUNK = 10000
# Dec 2026 keyword read: names people actually search, highest intent first.
DEMAND = (
    "playwright", "git", "blender", "chrome-devtools", "chrome devtools", "linear",
    "obsidian", "context7", "figma", "zapier", "linkedin", "grafana", "stripe", "discord",
)


def prioritize(urls, rows):
    by = {x.get("slug"): x for x in rows or [] if x.get("slug")}

    def key(item):
        url, _mod = item
        if "/s/" not in url:
            return (0, 0, 0, url)
        slug = url.split("/s/", 1)[1].strip("/")
        row = by.get(slug) or {}
        blob = " ".join((slug, row.get("name") or "", row.get("title") or "")).lower()
        demand = next((i for i, term in enumerate(DEMAND) if term in blob), len(DEMAND))
        npm = -(row.get("npm_weekly") or 0)
        return (1, demand, npm, slug)

    return sorted(urls, key=key)


def _urlset(chunk):
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, modified in chunk:
        priority = "1.0" if url.rstrip("/") == SITE else ("0.8" if "/s/" not in url else "0.6")
        parts.append("<url><loc>" + html.escape(url) + "</loc><lastmod>" + html.escape(modified)
                     + "</lastmod><priority>" + priority + "</priority></url>")
    parts.append("</urlset>")
    return "".join(parts)


def write(static, urls, day, chunk=CHUNK):
    static = Path(static)
    urls = list(urls)
    if len(urls) <= chunk:
        (static / "sitemap.xml").write_text(_urlset(urls))
        return ["sitemap.xml"]
    names = []
    for i in range(0, len(urls), chunk):
        name = "sitemap-%d.xml" % (len(names) + 1)
        names.append(name)
        (static / name).write_text(_urlset(urls[i:i + chunk]))
    index = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
             + "".join("<sitemap><loc>%s/%s</loc><lastmod>%s</lastmod></sitemap>" % (SITE, name, html.escape(day)) for name in names)
             + "</sitemapindex>")
    (static / "sitemap.xml").write_text(index)
    return names
