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
YEAR = ["2026"]  # set from the snapshot date by write()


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
            "<div class=\"nav-links\"><a href=\"/#index\">Search</a><a href=\"/categories/\">Categories</a><a href=\"/servers/\">Products</a><a href=\"/remote/\">Remote</a><a href=\"/stats/\">Stats</a><a href=\"/guides/\">Guides</a></div></div></nav>"
            f"<main class=\"detail hub\"><div class=\"wrap\">{nav}{body}</div></main>"
            "<footer><div class=\"wrap\"><p>Data: the <a class=\"inl\" href=\"https://registry.modelcontextprotocol.io/\" rel=\"noopener\">official Model Context Protocol registry</a>, "
            "refreshed daily. Listings are publisher declarations, not safety or availability checks. Published by <a class=\"inl\" href=\"https://kymatalabs.com/\">Kymata Labs</a>.</p>"
            "<div class=\"foot-row\"><a href=\"/\">Search all servers</a><a href=\"/categories/\">All categories</a><a href=\"/llms.txt\">llms.txt</a><a href=\"/privacy.html\">Privacy</a></div></div></footer>"
            "<script>document.addEventListener('click',function(e){var b=e.target.closest('.copy');if(!b)return;var h=b.closest('[data-copy]');if(!h||!navigator.clipboard)return;"
            "navigator.clipboard.writeText(h.getAttribute('data-copy')).then(function(){b.textContent='copied ✓';setTimeout(function(){b.textContent='copy'},1400);});});</script>"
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
    year = YEAR[0]
    for t in (f"{cat} MCP Servers {year} ({n:,}) | MCP Index", f"{cat} MCP Servers ({n:,}) | MCP Index", f"{cat} MCP Servers | MCP Index", f"{cat} MCP Servers"):
        if len(t) <= 60:
            return t
    return t[:59] + "…"


def write(static, data):
    """Write hub pages; return [(url, lastmod)] for the sitemap."""
    static = pathlib.Path(static)
    day = data["generated_date"]
    YEAR[0] = day[:4]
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


# Named-server topics. Match is whole-word over title, description and the name
# without its namespace. VENDOR_NAMESPACES lists registry namespaces owned by the
# product's maker (the registry authenticates namespace ownership), used only to
# label entries "published under the vendor's namespace" — never "best".
TOPICS = [
    ("github", "GitHub", r"github", ("io.github.github/",)),
    ("postgres", "PostgreSQL", r"postgres|postgresql", ()),
    ("playwright", "Playwright", r"playwright", ("io.github.microsoft/playwright",)),
    ("figma", "Figma", r"figma", ()),
    ("jira", "Jira & Atlassian", r"jira|atlassian|confluence", ()),
    ("notion", "Notion", r"notion", ("com.notion/",)),
    ("supabase", "Supabase", r"supabase", ("com.supabase/",)),
    ("slack", "Slack", r"slack", ()),
    ("filesystem", "Filesystem", r"filesystem|file system", ("io.github.modelcontextprotocol/",)),
    ("stripe", "Stripe", r"stripe", ()),
    ("shopify", "Shopify", r"shopify", ()),
    ("gmail", "Gmail", r"gmail", ()),
    ("docker", "Docker", r"docker", ()),
    ("kubernetes", "Kubernetes", r"kubernetes|k8s", ()),
    ("aws", "AWS", r"aws|amazon web services", ()),
    ("sentry", "Sentry", r"sentry", ("io.github.getsentry/",)),
    ("google-drive", "Google Drive", r"google drive", ()),
    ("browser", "Browser automation", r"browser|playwright|puppeteer|selenium", ()),
]
MIN_TOPIC = 5


def topic_matches(rows, pattern):
    import re
    rx = re.compile(r"(?<![a-z0-9])(" + pattern + r")(?![a-z0-9])")
    return [x for x in rows if rx.search(" ".join([x.get("title") or "", x.get("description") or "", (x.get("name") or "").split("/", 1)[-1]]).lower())]


def vendor_row(x, prefixes):
    tag = '<span class="new">Vendor namespace</span> ' if any((x.get("name") or "").lower().startswith(p) for p in prefixes) else ""
    return row(x).replace("<h3>", "<h3>" + tag, 1) if tag else row(x)


def write_topics(static, data):
    static = pathlib.Path(static)
    day = data["generated_date"]
    listed_all, ext_all = data["servers"], data.get("extended") or []
    urls, made = [], []
    for slug, label, pattern, vendors in TOPICS:
        listed, ext = topic_matches(listed_all, pattern), topic_matches(ext_all, pattern)
        n = len(listed) + len(ext)
        if n < MIN_TOPIC:
            continue
        own = [x for x in listed + ext if any((x.get("name") or "").lower().startswith(p) for p in vendors)]
        remote = sum(1 for x in listed + ext if x.get("transport") == "Remote")
        url = f"{SITE}/servers/{slug}/"
        title = next(t for t in (f"{label} MCP Server: URL, Setup & {n:,} Options | MCP Index", f"{label} MCP Servers ({n:,}) | MCP Index", f"{label} MCP Servers | MCP Index", f"{label} MCP Servers") if len(t) <= 60)
        desc = clamp(f"{n:,} {label} MCP servers in the official MCP registry as of {day}, {remote:,} of them remote, with install commands or endpoints and update dates for each.")
        own_txt = (" Published under the vendor's own registry namespace: " + ", ".join(f'<a href="/s/{esc(x["slug"])}">{esc(x["name"])}</a>' for x in own[:3]) + ".") if own else ""
        intro = (f'<p class="d-desc"><strong>As of {esc(day)}, {n:,} servers in the official MCP registry mention {esc(label)}</strong>: '
                 f'{len(listed):,} updated in the last 30 days and {len(ext):,} updated 31–120 days ago; {remote:,} are remote (hosted).{own_txt} '
                 'Entries are publisher declarations, listed newest registry update first; check each publisher before connecting.</p>')
        body = (f'<h1>{esc(label)} MCP servers</h1>{intro}'
                f'<section class="d-card" id="recent"><h2 class="d-h">Updated in the last 30 days <span class="d-h-n">{len(listed):,}</span></h2>'
                f'<div class="rows">{"".join(vendor_row(x, vendors) for x in sorted(listed, key=lambda x: (not any((x.get("name") or "").lower().startswith(p) for p in vendors)))[:LISTED_CAP])}</div></section>'
                + (f'<section class="d-card" id="maintained"><h2 class="d-h">Updated 31–120 days ago <span class="d-h-n">{len(ext):,}</span></h2>'
                   f'<div class="rows">{"".join(vendor_row(x, vendors) for x in ext[:EXTENDED_CAP])}</div></section>' if ext else ''))
        items = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{label} MCP servers", "numberOfItems": n,
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/s/{x['slug']}", "name": x.get("title") or x["name"]} for i, x in enumerate((listed + ext)[:100])]}
        crumbs = [("Home", SITE + "/"), ("Topics", SITE + "/servers/"), (label, url)]
        made.append((slug, label, n))
        dest = static / "servers" / slug / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page(title, desc, url, crumbs, body, [items]))
        urls.append((url, day))
    # Remote hub
    rem = [x for x in listed_all if x.get("transport") == "Remote"]
    rem_ext = [x for x in ext_all if x.get("transport") == "Remote"]
    url = f"{SITE}/remote/"
    desc = clamp(f"{len(rem):,} remote (hosted) MCP servers updated in the last 30 days in the official MCP registry as of {day}, each with its declared endpoint and update date.")
    body = (f'<h1>Remote MCP servers</h1><p class="d-desc"><strong>As of {esc(day)}, {len(rem):,} of the {len(listed_all):,} listed servers in the official MCP registry are remote</strong> '
            f'— hosted by the publisher and reached over HTTP instead of installed locally. Another {len(rem_ext):,} remote servers were updated 31–120 days ago. '
            'Endpoints are publisher declarations; authentication and availability are not independently checked.</p>'
            f'<section class="d-card" id="recent"><h2 class="d-h">Newest remote servers <span class="d-h-n">{len(rem):,}</span></h2><div class="rows">{"".join(row(x) for x in rem[:LISTED_CAP])}</div></section>')
    items = {"@context": "https://schema.org", "@type": "ItemList", "name": "Remote MCP servers", "numberOfItems": len(rem),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/s/{x['slug']}", "name": x.get("title") or x["name"]} for i, x in enumerate(rem[:100])]}
    dest = static / "remote" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page(f"Remote MCP Servers: {len(rem):,} Hosted URLs ({day[:4]}) | MCP Index", desc, url, [("Home", SITE + "/"), ("Remote servers", url)], body, [items]))
    urls.append((url, day))
    # Topics index
    links = "".join(f'<a class="chip" href="/servers/{s}/">{esc(l)}<span class="n">{n:,}</span></a>' for s, l, n in made)
    body = (f'<h1>MCP servers by product</h1><p class="d-desc"><strong>As of {esc(day)}, {len(made)} products each have at least {MIN_TOPIC} servers in the official MCP registry.</strong> '
            'Each page lists every server that names the product, newest first, and marks entries published under the vendor\'s own namespace.</p>'
            f'<section class="d-card"><div class="filters">{links}<a class="chip" href="/remote/">Remote servers</a><a class="chip" href="/categories/">All categories</a></div></section>')
    tdesc = clamp(f"MCP servers grouped by product as of {day}: GitHub, PostgreSQL, Playwright, Figma, Jira, Notion, Supabase, Slack and more, from the official MCP registry.")
    dest = static / "servers" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page("MCP Servers by Product | MCP Index", tdesc, SITE + "/servers/", [("Home", SITE + "/"), ("Topics", SITE + "/servers/")], body))
    urls.append((SITE + "/servers/", day))
    return urls


def write_stats(static, data):
    """/stats/ and /stats.json: dated counts from the completed registry traversal."""
    import collections
    static = pathlib.Path(static)
    day, at = data["generated_date"], data["generated_at"]
    rows, ext = data["servers"], data.get("extended") or []
    listed = len(rows)
    remote = sum(1 for x in rows if x.get("transport") == "Remote")
    local = sum(1 for x in rows if x.get("transport") == "Local")
    regs = collections.Counter(r for x in rows for r in (x.get("registries") or []) if r != "hosted")
    ns = collections.Counter("GitHub account (io.github.*)" if (x.get("name") or "").startswith("io.github.") else "Own domain namespace" for x in rows)
    cats = sorted(((c, n) for c, n in (data.get("category_counts") or {}).items()), key=lambda x: -x[1])
    by_day = collections.Counter((x.get("published_at") or "")[:10] for x in rows if x.get("published_at"))
    days = sorted(d for d in by_day if d and d <= day)[-30:]
    pct = lambda a, b: f"{(100 * a / b):.1f}%" if b else "0%"
    stats = {"schema_version": 1, "snapshot": at, "source": "https://registry.modelcontextprotocol.io/v0.1/servers (latest versions, cursor traversal completed)",
             "registry_records": data["registry_records"], "deleted": data["deleted_count"], "deprecated": data["deprecated_count"],
             "active_updated_within_30_days": listed, "active_not_updated_within_30_days": data["outside_window_count"],
             "indexable_31_to_120_days_with_source": len(ext), "new_in_last_7_days": data["new_this_week"],
             "listed_by_transport": {"remote": remote, "local": local, "unknown": listed - remote - local},
             "listed_by_package_registry": dict(regs.most_common()), "listed_by_namespace_type": dict(ns),
             "listed_by_category": dict(cats), "listed_first_published_per_day": {d: by_day[d] for d in days},
             "notes": ["Counts are registry declarations, not usage, quality or availability.", "Categories are keyword-inferred from names and descriptions."]}
    (static / "stats.json").write_text(json.dumps(stats, indent=2))
    tr = "".join(f"<tr><td>{esc(k)}</td><td>{v:,}</td><td>{pct(v, listed)}</td></tr>" for k, v in [("Remote (hosted)", remote), ("Local (stdio)", local), ("Not declared", listed - remote - local)])
    rg = "".join(f"<tr><td>{esc(k)}</td><td>{v:,}</td></tr>" for k, v in regs.most_common(8))
    ct = "".join(f'<tr><td><a href="/category/{category_slug(c)}/">{esc(c)}</a></td><td>{n:,}</td><td>{pct(n, listed)}</td></tr>' if c != "Other" else f"<tr><td>{esc(c)}</td><td>{n:,}</td><td>{pct(n, listed)}</td></tr>" for c, n in cats)
    dd = "".join(f"<tr><td><time datetime=\"{d}\">{d}</time></td><td>{by_day[d]:,}</td></tr>" for d in reversed(days[-14:]))
    total = data["registry_records"]
    lede = (f"As of {day}, the official MCP registry holds {total:,} latest-version server records. {listed:,} ({pct(listed, total)}) are active and were updated in the last 30 days; "
            f"{data['outside_window_count']:,} are active but quieter, {data['deprecated_count']:,} are deprecated and {data['deleted_count']:,} deleted. "
            f"Of the recently updated servers, {pct(remote, listed)} are remote (hosted) and {data['new_this_week']:,} were first published in the last 7 days.")
    body = (f'<h1>State of the MCP registry</h1><p class="d-desc" id="summary"><strong>{esc(lede)}</strong></p>'
            f'<p class="run-note">Snapshot <time datetime="{esc(at)}">{esc(at)}</time>, from a complete cursor traversal of the official registry API. Machine-readable: <a href="/stats.json">/stats.json</a>. Refreshed daily.</p>'
            '<section class="d-card" id="lifecycle"><h2 class="d-h">Registry records by status</h2><table class="stats"><thead><tr><th>Status</th><th>Records</th><th>Share</th></tr></thead><tbody>'
            + "".join(f"<tr><td>{esc(k)}</td><td>{v:,}</td><td>{pct(v, total)}</td></tr>" for k, v in [("Active, updated in last 30 days", listed), ("Active, not updated in 30 days", data["outside_window_count"]), ("Deprecated", data["deprecated_count"]), ("Deleted", data["deleted_count"])])
            + '</tbody></table></section>'
            f'<section class="d-card" id="transport"><h2 class="d-h">How recently updated servers connect</h2><table class="stats"><thead><tr><th>Transport</th><th>Servers</th><th>Share</th></tr></thead><tbody>{tr}</tbody></table></section>'
            f'<section class="d-card" id="packages"><h2 class="d-h">Package registries declared</h2><table class="stats"><thead><tr><th>Registry</th><th>Servers</th></tr></thead><tbody>{rg}</tbody></table></section>'
            f'<section class="d-card" id="categories"><h2 class="d-h">Servers by category</h2><table class="stats"><thead><tr><th>Category</th><th>Servers</th><th>Share</th></tr></thead><tbody>{ct}</tbody></table></section>'
            f'<section class="d-card" id="new"><h2 class="d-h">New servers per day (first published)</h2><table class="stats"><thead><tr><th>Date</th><th>Servers</th></tr></thead><tbody>{dd}</tbody></table></section>')
    url = SITE + "/stats/"
    desc = clamp(f"MCP registry statistics as of {day}: {total:,} server records, {listed:,} updated in 30 days, {pct(remote, listed)} remote, new servers per day and counts by category.")
    dataset = {"@context": "https://schema.org", "@type": "Dataset", "name": "State of the MCP registry", "description": lede, "url": url,
               "dateModified": at, "creator": {"@type": "Organization", "name": "Kymata Labs", "url": "https://kymatalabs.com/"},
               "isBasedOn": "https://registry.modelcontextprotocol.io/", "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/stats.json"}]}
    dest = static / "stats" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page(f"MCP Server Stats {day[:4]}: {listed:,} Servers Tracked | MCP Index", desc, url, [("Home", SITE + "/"), ("Registry statistics", url)], body, [dataset]))
    return [(url, day)]
