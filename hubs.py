"""Static hub pages: /categories/ and /category/<slug>/.

Every number and line on these pages comes from the verified snapshot rows
(registry declarations plus the keyword-inferred category). Nothing is ranked
by quality; servers are ordered by their recorded registry update, newest first.
"""
import html, json, pathlib
from build_data import category_slug

SITE = "https://mcp.kymatalabs.com"
FONTS = "https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700;800&family=Hanken+Grotesk:wght@300;400;500&family=Space+Mono:wght@400;700&display=swap"
LISTED_CAP = 120
EXTENDED_CAP = 60
SKIP = {"Other"}


def esc(v):
    return html.escape(str(v if v is not None else ""), quote=True)


def ld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def clamp(text, lo=120, hi=160):
    text = " ".join(text.split())
    if len(text) > hi:
        cut = text[:hi - 1]
        text = cut[:cut.rfind(" ")].rstrip(" ,.;:") + "…"
    return text


def page(title, desc, canonical, crumbs, body, extra_ld=()):
    graph = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]}] + list(extra_ld)
    nav = '<nav class="crumbs" aria-label="Breadcrumb">' + '<span class="sep">/</span>'.join(
        f'<a href="{esc(u.replace(SITE, "") or "/")}">{esc(n)}</a>' if i < len(crumbs) - 1 else f"<span>{esc(n)}</span>"
        for i, (n, u) in enumerate(crumbs)) + "</nav>"
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"UTF-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
            f"<title>{esc(title)}</title><meta name=\"description\" content=\"{esc(desc)}\"><link rel=\"canonical\" href=\"{esc(canonical)}\">"
            f"<meta property=\"og:title\" content=\"{esc(title)}\"><meta property=\"og:description\" content=\"{esc(desc)}\"><meta property=\"og:type\" content=\"website\">"
            f"<meta property=\"og:url\" content=\"{esc(canonical)}\"><meta property=\"og:image\" content=\"{SITE}/og-20261030.png\"><meta name=\"twitter:card\" content=\"summary_large_image\">"
            f"<script type=\"application/ld+json\">{ld(graph)}</script><meta name=\"theme-color\" content=\"#e7edf3\">"
            f"<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\"><link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>"
            f"<link href=\"{FONTS}\" rel=\"stylesheet\" media=\"print\" onload=\"this.media='all'\"><noscript><link href=\"{FONTS}\" rel=\"stylesheet\"></noscript>"
            "<link rel=\"icon\" href=\"/favicon.svg\"><link rel=\"stylesheet\" href=\"/style.css\">"
            "<script>(function(){try{var t=localStorage.getItem(\"theme\");if(!t){t=(window.matchMedia&&window.matchMedia(\"(prefers-color-scheme:dark)\").matches)?\"dark\":\"light\";}document.documentElement.dataset.theme=t;}catch(e){}})();</script>"
            "</head><body><nav id=\"nav\"><div class=\"wrap nav-in\"><a class=\"brand\" href=\"/\">The MCP Index <span class=\"by\">// Kymata Labs</span></a>"
            "<div class=\"nav-links\"><a href=\"/#index\">Search</a><a href=\"/categories/\">Categories</a></div></div></nav>"
            f"<main class=\"detail hub\"><div class=\"wrap\">{nav}{body}</div></main>"
            "<footer><div class=\"wrap\"><p>Data: the <a class=\"inl\" href=\"https://registry.modelcontextprotocol.io/\" rel=\"noopener\">official Model Context Protocol registry</a>, "
            "refreshed daily. Listings are publisher declarations, not safety or availability checks. Published by <a class=\"inl\" href=\"https://kymatalabs.com/\">Kymata Labs</a>.</p>"
            "<div class=\"foot-row\"><a href=\"/\">Search all servers</a><a href=\"/categories/\">All categories</a><a href=\"/llms.txt\">llms.txt</a><a href=\"/privacy.html\">Privacy</a></div></div></footer>"
            "</body></html>")


def row(x):
    when = (x.get("updated_at") or "")[:10]
    stamp = f'Updated <time datetime="{esc(x.get("updated_at"))}">{esc(when)}</time>' if when else "Update date not recorded"
    return (f'<a class="row" href="/s/{esc(x["slug"])}"><div class="nm"><h3>{esc(x.get("title") or x["name"])}</h3>'
            f'<div class="ns">{esc(x["name"])}</div><p>{esc(x.get("description"))}</p></div>'
            f'<div class="cat">{esc(x.get("transport"))}</div><div class="health">{stamp}</div><div class="cat tcell"></div></a>')


def groups(data):
    out = {}
    for state, rows in (("listed", data["servers"]), ("extended", data.get("extended") or [])):
        for x in rows:
            out.setdefault(x.get("category") or "Other", {"listed": [], "extended": []})[state].append(x)
    return out


def category_title(cat, n):
    for t in (f"{cat} MCP Servers ({n:,}) | MCP Index", f"{cat} MCP Servers | MCP Index", f"{cat} MCP Servers"):
        if len(t) <= 60:
            return t
    return t[:59] + "…"


def write(static, data):
    """Write hub pages; return [(url, lastmod)] for the sitemap."""
    static = pathlib.Path(static)
    day = data["generated_date"]
    g = groups(data)
    cats = sorted((c for c in g if c not in SKIP), key=lambda c: -len(g[c]["listed"]))
    urls = [(SITE + "/categories/", day)]
    links = "".join(f'<a class="chip" href="/category/{category_slug(c)}/">{esc(c)}<span class="n">{len(g[c]["listed"]):,}</span></a>' for c in cats)
    for c in cats:
        listed, ext = g[c]["listed"], g[c]["extended"]
        n = len(listed)
        remote = sum(1 for x in listed if x.get("transport") == "Remote")
        local = sum(1 for x in listed if x.get("transport") == "Local")
        slug = category_slug(c)
        url = f"{SITE}/category/{slug}/"
        title = category_title(c, n)
        desc = clamp(f"{n:,} {c} MCP servers in the official MCP registry as of {day}: {remote:,} remote and {local:,} local, each with its install command or endpoint and update date.")
        intro = (f'<p class="d-desc"><strong>As of {esc(day)}, the official MCP registry lists {n:,} active {esc(c)} MCP servers updated in the last 30 days</strong>: '
                 f'{remote:,} remote (hosted) and {local:,} local (stdio). '
                 + (f'Another {len(ext):,} were last updated 31–120 days ago and still declare a source repository and install details. ' if ext else '')
                 + 'Categories are inferred from each server\'s name and description; servers are listed newest registry update first, not ranked by quality.</p>')
        body = (f'<h1>{esc(c)} MCP servers</h1>{intro}'
                f'<section class="d-card" id="recent"><h2 class="d-h">Updated in the last 30 days <span class="d-h-n">{n:,}</span></h2>'
                f'<div class="rows">{"".join(row(x) for x in listed[:LISTED_CAP])}</div>'
                + (f'<p class="run-note">Showing the {LISTED_CAP} most recently updated. <a href="/#index">Search and filter all {n:,}</a>.</p>' if n > LISTED_CAP else '')
                + '</section>'
                + (f'<section class="d-card" id="maintained"><h2 class="d-h">Updated 31–120 days ago <span class="d-h-n">{len(ext):,}</span></h2>'
                   f'<div class="rows">{"".join(row(x) for x in ext[:EXTENDED_CAP])}</div></section>' if ext else '')
                + f'<section class="d-card" id="other-categories"><h2 class="d-h">Other categories</h2><div class="filters">{links}</div></section>')
        items = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{c} MCP servers", "numberOfItems": n,
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/s/{x['slug']}", "name": x.get("title") or x["name"]} for i, x in enumerate(listed[:100])]}
        crumbs = [("Home", SITE + "/"), ("Categories", SITE + "/categories/"), (c, url)]
        dest = static / "category" / slug / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page(title, desc, url, crumbs, body, [items]))
        urls.append((url, day))
    total = sum(len(g[c]["listed"]) for c in cats)
    other = len(g.get("Other", {}).get("listed", []))
    desc = clamp(f"Browse {len(cats)} categories of MCP servers from the official registry as of {day}: databases, browser automation, search, code, cloud, finance and more, with counts.")
    body = (f'<h1>MCP server categories</h1><p class="d-desc"><strong>As of {esc(day)}, {total:,} of {data["server_count"]:,} listed MCP servers fall into {len(cats)} categories</strong> '
            f'inferred from each server\'s name and description; {other:,} do not state a clear domain and are searchable from the home page.</p>'
            f'<section class="d-card"><div class="filters">{links}</div></section>')
    items = {"@context": "https://schema.org", "@type": "ItemList", "name": "MCP server categories", "numberOfItems": len(cats),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/category/{category_slug(c)}/", "name": c} for i, c in enumerate(cats)]}
    dest = static / "categories" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page("MCP Server Categories | MCP Index", desc, SITE + "/categories/", [("Home", SITE + "/"), ("Categories", SITE + "/categories/")], body, [items]))
    return urls
