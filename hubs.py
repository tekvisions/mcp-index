"""Static hub pages: /categories/ and /category/<slug>/.

Every number and line on these pages comes from the verified snapshot rows
(registry declarations plus the keyword-inferred category). Nothing is ranked
by quality; servers are ordered by their recorded registry update, newest first.
"""
import html, json, pathlib
import ads
import shell
from build_data import indexable_first
from build_data import category_slug, display_name, install_command

SITE = "https://getmcpindex.com"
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


def trust_layout(kicker, h1, lede, byline, sections, lead="", glance=""):
    """Trust and legal pages: hero card, optional lead card, at-a-glance grid, sticky contents and numbered section cards.

    sections: [(id, title, inner_html)]. Mirrors the kymatahealth.com trust-page layout in Concept D tokens.
    """
    toc = "".join(f'<li><a href="#{sid}"><span class="tp-n">{i:02d}</span>{html.escape(t)}</a></li>'
                  for i, (sid, t, _inner) in enumerate(sections, 1))
    secs = "".join(f'<section class="d-card tp-sec" id="{sid}"><span class="tp-n">{i:02d}</span><h2 class="d-h">{html.escape(t)}</h2>'
                   f'<div class="tp-prose">{inner}</div></section>'
                   for i, (sid, t, inner) in enumerate(sections, 1))
    return (f'<header class="tp-hero"><span class="kicker">{html.escape(kicker)}</span><h1>{html.escape(h1)}</h1>'
            f'<p class="lede">{lede}</p><p class="byline">{byline}</p></header>'
            + lead + glance
            + f'<div class="tp-body"><nav class="tp-toc" aria-label="On this page"><p class="tp-toc-h">On this page</p><ol>{toc}</ol></nav>'
            f'<div class="tp-main">{secs}</div></div>')


def page(title, desc, canonical, crumbs, body, extra_ld=(), late_dock=False, show_crumbs=True):
    """Every hub and guide page: shared shell, a terrain strip holding the crumbs and H1, then the body."""
    graph = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]}] + list(extra_ld)
    nav = ('<nav class="crumbs" aria-label="Breadcrumb">' + '<i>/</i>'.join(
        f'<a href="{esc(u.replace(SITE, "") or "/")}">{esc(n)}</a>' if i < len(crumbs) - 1 else f"<span>{esc(n)}</span>"
        for i, (n, u) in enumerate(crumbs)) + "</nav>") if show_crumbs else ""
    cut = body.find("</h1>")
    heading, rest = (body[:cut + 5], body[cut + 5:]) if body.startswith("<h1>") and cut > 0 else ("", body)
    path = canonical.replace(SITE, "")
    active = "/" if path.startswith("/servers/") else "/categories/" if path.startswith("/category/") else next((u for _, u in shell.NAV if u != "/" and path.startswith(u.rstrip("/"))), "")
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"UTF-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
            f"<title>{esc(title)}</title><meta name=\"description\" content=\"{esc(desc)}\"><link rel=\"canonical\" href=\"{esc(canonical)}\">"
            f"<meta property=\"og:title\" content=\"{esc(title)}\"><meta property=\"og:description\" content=\"{esc(desc)}\"><meta property=\"og:type\" content=\"website\">"
            f"<meta property=\"og:site_name\" content=\"{shell.BRAND}\">"
            f"<meta property=\"og:url\" content=\"{esc(canonical)}\"><meta property=\"og:image\" content=\"{SITE}/og-20261030.png\"><meta name=\"twitter:card\" content=\"summary_large_image\">"
            f"<meta name=\"twitter:title\" content=\"{esc(title)}\"><meta name=\"twitter:description\" content=\"{esc(desc)}\"><meta name=\"twitter:image\" content=\"{SITE}/og-20261030.png\">"
            f"<script type=\"application/ld+json\">{ld(graph)}</script>{shell.head()}</head><body>{shell.header(active)}"
            f"<main class=\"detail hub\"><div class=\"wrap\">{nav}{heading}{rest}</div></main>{shell.footer(late=late_dock, path=path)}{shell.scripts()}</body></html>")


def dn(x):
    """The readable name every list row shows (same rule as the server page heading)."""
    return display_name(x.get("title"), x.get("name"))


def not_found(data=None):
    """Branded 404 body, shared by static misses and unknown /s/ slugs. Not indexable, no canonical."""
    if data:
        shell.bind(data)
    pool = (data or {}).get("not_found_hits") or sorted((data or {}).get("servers") or [], key=lambda x: -(x.get("npm_weekly") or 0))[:2]
    matches = ""
    if pool:
        def hit(x):
            kind = "Remote · HTTP" if x.get("transport") == "Remote" else "Local · stdio"
            when = (x.get("updated") or x.get("updated_at") or "")[:10]
            cat = f'<div class="meta hide-m">{esc(x.get("category") or "")}</div>' if x.get("category") else ""
            date = f'<div class="meta r n dim" style="font-size:13px">{esc(when)}</div>' if when else ""
            return (f'<a class="row" href="/s/{esc(x.get("slug") or "")}"><div class="nm"><b>{esc(dn(x))}</b>'
                    f'<span class="id">{esc(x.get("name") or "")}</span><p>{esc(x.get("description") or "")}</p></div>'
                    f'{cat}<div class="meta chips"><span class="badge">{kind}</span></div>{date}</a>')
        matches = ('<div class="kicker" style="color:var(--ink3)">Closest matches</div><div class="list" style="margin-top:10px">'
                   + "".join(hit(x) for x in pool) + "</div>")
    phrase = shell.search_phrase()
    query = (data or {}).get("not_found_query") or ""
    body = ('<div class="miss" style="max-width:760px;margin:0 auto;text-align:center;padding-top:24px">'
            '<div class="mono" style="font-size:15px;color:var(--acc)">404 · not found</div>'
            "<h1>That page isn't in the index</h1>"
            '<p class="lead" style="margin:14px auto 0">The server may have been renamed or removed from the registry. Search for it:</p>'
            f'<form class="search" action="/" method="get" role="search" aria-label="Find a missing page" style="margin-top:24px;height:60px;text-align:left">'
            f'{shell._SEARCH}<input class="q" name="q" type="search" value="{esc(query)}" placeholder="{esc(phrase)}" aria-label="{esc(phrase)}">'
            f'<span class="kbd hide-m">⌘K</span><button class="go" type="submit" aria-label="Search">{shell._SEARCH}</button></form></div>'
            f'<div style="max-width:760px;margin:24px auto 0">{matches}'
            '<div class="chips" style="justify-content:center;margin-top:24px">'
            '<a class="btn" href="/">Home</a><a class="btn" href="/best-mcp-servers/">Best MCP servers</a>'
            '<a class="btn" href="/categories/">Categories</a></div></div>')
    text = page("Page not found" + shell.SUFFIX, "This page does not exist on getmcpindex. Search the official MCP registry snapshot or browse servers by category.",
                SITE + "/404", [("Home", SITE + "/"), ("Not found", SITE + "/404")], body, late_dock=True, show_crumbs=False)
    text = text.replace(f'<link rel="canonical" href="{SITE}/404">', '<meta name="robots" content="noindex">')
    return text.replace(f'<meta property="og:url" content="{SITE}/404">', "")


def row(x):
    when = (x.get("updated_at") or "")[:10]
    stamp = f'Updated <time datetime="{esc(x.get("updated_at"))}">{esc(shell.human_day(when))}</time>' if when else "Update date not recorded"
    return (f'<a class="row" href="/s/{esc(x["slug"])}"><div class="nm"><h3>{esc(dn(x))}</h3>'
            f'<div class="ns">{esc(x["name"])}</div><p>{esc(x.get("description"))}</p></div>'
            f'<div class="cat">{esc(x.get("transport"))}</div><div class="health">{stamp}</div><div class="cat tcell"></div></a>')


def used_row(x):
    """A category row ranked by weekly npm installs: the count replaces the update date."""
    html = row(x)
    a, b = html.index('<div class="health">'), html.index('<div class="cat tcell">')
    return html[:a] + f'<div class="health">{int(x["npm_weekly"]):,} npm installs / week</div>' + html[b:]


def most_used(rows, cap=10):
    return sorted((x for x in rows if isinstance(x.get("npm_weekly"), int) and x["npm_weekly"] > 0), key=lambda x: -x["npm_weekly"])[:cap]


def groups(data):
    out = {}
    for state, rows in (("listed", data["servers"]), ("extended", data.get("extended") or [])):
        for x in rows:
            out.setdefault(x.get("category") or "Other", {"listed": [], "extended": []})[state].append(x)
    return out


def category_title(cat, n):
    year = YEAR[0]
    for t in (f"{cat} MCP Servers {year} ({n:,})" + shell.SUFFIX, f"{cat} MCP Servers ({n:,})" + shell.SUFFIX, f"{cat} MCP Servers" + shell.SUFFIX, f"{cat} MCP Servers"):
        if len(t) <= 60:
            return t
    return t[:59] + "…"


def write(static, data):
    """Write hub pages; return [(url, lastmod)] for the sitemap."""
    shell.bind(data)
    static = pathlib.Path(static)
    day = data["generated_date"]
    YEAR[0] = day[:4]
    g = groups(data)
    cats = sorted((c for c in g if c not in SKIP), key=lambda c: -len(g[c]["listed"]))
    urls = [(SITE + "/categories/", day)]
    links = "".join(f'<a class="chip" href="/category/{category_slug(c)}/">{esc(c)}<span class="n">{len(g[c]["listed"]):,}</span></a>' for c in cats)
    for c in cats:
        listed, ext = g[c]["listed"], g[c]["extended"]
        listed, ext = indexable_first(listed), indexable_first(ext)  # indexable servers first; counts and shares below do not depend on order
        n = len(listed)
        remote = sum(1 for x in listed if x.get("transport") == "Remote")
        local = sum(1 for x in listed if x.get("transport") == "Local")
        slug = category_slug(c)
        url = f"{SITE}/category/{slug}/"
        title = category_title(c, n)
        desc = clamp(f"{n:,} {c} MCP servers in the official MCP registry as of {day}: {remote:,} remote and {local:,} local, each with its install command or endpoint and update date.")
        intro = (f'<p class="d-desc"><strong>As of {esc(day)}, the official MCP registry lists {n:,} active {esc(c)} MCP servers updated in the last 30 days</strong>: '
                 f'{remote:,} remote (hosted) and {local:,} local (stdio). '
                 + (f'Another {len(ext):,} were last updated 31–120 days ago and still declare a source repository and install details. ' if ext else ''))
        top = most_used(listed + ext)
        order = ('the page lists the most used this week first (by npm installs), then servers offered to search engines, then the rest by newest registry update. Neither order is a quality ranking.' if top
                 else 'servers offered to search engines are listed first, then the rest by newest registry update, not ranked by quality.')
        intro += f'Categories are inferred from each server\'s name and description; {order}</p>'
        body = (f'<h1>{esc(c)} MCP servers</h1>{intro}'
                + (f'<section class="d-card" id="most-used"><h2 class="d-h">Most used this week</h2>'
                   f'<div class="rows">{"".join(used_row(x) for x in top)}</div>'
                   '<p class="run-note">Ranked by npm installs in the last 7 days; servers without an npm package are not counted. Installs are not a quality or safety review.</p></section>' if top else '')
                + f'<section class="d-card" id="recent"><h2 class="d-h">Updated in the last 30 days <span class="d-h-n">{n:,}</span></h2>'
                f'<div class="rows">{ads.feed(row(x) for x in listed[:LISTED_CAP])}</div>'
                + (f'<p class="run-note">Showing {LISTED_CAP} servers, those offered to search engines first. <a href="/#index">Search and filter all {n:,}</a>.</p>' if n > LISTED_CAP else '')
                + '</section>'
                + (f'<section class="d-card" id="maintained"><h2 class="d-h">Updated 31–120 days ago <span class="d-h-n">{len(ext):,}</span></h2>'
                   f'<div class="rows">{ads.feed(row(x) for x in ext[:EXTENDED_CAP])}</div></section>' if ext else '')
                + f'<section class="d-card" id="other-categories"><h2 class="d-h">Other categories</h2><div class="filters">{links}</div></section>')
        items = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{c} MCP servers", "numberOfItems": n,
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/s/{x['slug']}", "name": dn(x)} for i, x in enumerate(listed[:100])]}
        crumbs = [("Home", SITE + "/"), ("Categories", SITE + "/categories/"), (c, url)]
        dest = static / "category" / slug / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page(title, desc, url, crumbs, body, [items]))
        urls.append((url, day))
    total = sum(len(g[c]["listed"]) for c in cats)
    top = max((len(g[c]["listed"]) for c in cats), default=1) or 1
    tiles = "".join(
        f'<a class="cat-tile" href="/category/{category_slug(c)}/"><span class="cat-name">{esc(c)}</span>'
        f'<span class="cat-n"><b class="num">{len(g[c]["listed"]):,}</b> server{"" if len(g[c]["listed"]) == 1 else "s"}</span>'
        + (f'<span class="cat-top">{esc(", ".join((dn(x)) for x in g[c]["listed"][:2]))}</span>' if g[c]["listed"] else "")
        + f'<span class="cat-bar" aria-hidden="true"><i style="width:{max(3, round(100 * len(g[c]["listed"]) / top))}%"></i></span></a>'
        for c in cats)
    other = len(g.get("Other", {}).get("listed", []))
    desc = clamp(f"Browse {len(cats)} categories of MCP servers from the official registry as of {day}: databases, browser automation, search, code, cloud, finance and more, with counts.")
    body = (f'<h1>MCP server categories</h1><p class="d-desc"><strong>As of {esc(day)}, {total:,} of {data["server_count"]:,} listed MCP servers fall into {len(cats)} categories</strong> '
            f'inferred from each server\'s name and description; {other:,} do not state a clear domain and are searchable from the home page.</p>'
            f'<div class="cat-grid">{tiles}</div>')
    items = {"@context": "https://schema.org", "@type": "ItemList", "name": "MCP server categories", "numberOfItems": len(cats),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/category/{category_slug(c)}/", "name": c} for i, c in enumerate(cats)]}
    dest = static / "categories" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page("MCP Server Categories" + shell.SUFFIX, desc, SITE + "/categories/", [("Home", SITE + "/"), ("Categories", SITE + "/categories/")], body, [items]))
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
    # Added 2026-12-02 from the DataForSEO "{product} mcp server" keyword set, kept only where the registry
    # has at least MIN_TOPIC matching servers. Ambiguous names carry a narrower pattern.
    ("git", "Git", r"git", ()),
    ("blender", "Blender", r"blender", ()),
    ("linear", "Linear", r"linear\.app|linear (?:app|issues?|tickets?|projects?|workspace|cli)|linear-mcp|linear-cli", ()),
    ("obsidian", "Obsidian", r"obsidian", ()),
    ("salesforce", "Salesforce", r"salesforce", ()),
    ("chrome-devtools", "Chrome DevTools", r"chrome devtools|chrome dev tools|chrome-devtools|devtools protocol", ()),
    ("unity", "Unity", r"unity", ()),
    ("linkedin", "LinkedIn", r"linkedin", ()),
    ("snowflake", "Snowflake", r"snowflake", ()),
    ("gitlab", "GitLab", r"gitlab", ()),
    ("cloudflare", "Cloudflare", r"cloudflare", ()),
    ("robinhood", "Robinhood", r"robinhood", ()),
    ("n8n", "n8n", r"n8n", ()),
    ("godot", "Godot", r"godot", ()),
    ("azure", "Azure", r"azure", ()),
    ("azure-devops", "Azure DevOps", r"azure devops|azure-devops|ado", ()),
    ("home-assistant", "Home Assistant", r"home assistant|home-assistant|homeassistant", ()),
    ("tradingview", "TradingView", r"tradingview", ()),
    ("google-workspace", "Google Workspace", r"google workspace|gsuite|g suite", ()),
    ("google-ads", "Google Ads", r"google ads|adwords", ()),
    ("meta-ads", "Meta Ads", r"meta ads|facebook ads|instagram ads", ()),
    ("hubspot", "HubSpot", r"hubspot", ()),
    ("servicenow", "ServiceNow", r"servicenow", ()),
    ("wordpress", "WordPress", r"wordpress", ()),
    ("zoho", "Zoho", r"zoho", ()),
    ("posthog", "PostHog", r"posthog", ()),
    ("quickbooks", "QuickBooks", r"quickbooks", ()),
    ("power-bi", "Power BI", r"power bi|powerbi", ()),
    ("google-analytics", "Google Analytics", r"google analytics|ga4", ()),
    ("google-docs", "Google Docs", r"google docs", ()),
    ("google-sheets", "Google Sheets", r"google sheets?", ()),
    ("google-calendar", "Google Calendar", r"google calendar", ()),
    ("google-search-console", "Google Search Console", r"search console", ()),
    ("perplexity", "Perplexity", r"perplexity", ()),
    ("shadcn", "shadcn/ui", r"shadcn", ()),
    ("outlook", "Outlook", r"outlook", ()),
    ("vscode", "VS Code", r"vs code|vscode|visual studio code", ()),
    ("zoom", "Zoom", r"zoom meetings?|zoom\\.us|zoom (?:api|app|calls?|recordings?|webinars?|transcripts?)|zoom-mcp", ()),
    ("clickup", "ClickUp", r"clickup", ()),
    ("reddit", "Reddit", r"reddit", ()),
    ("sharepoint", "SharePoint", r"sharepoint", ()),
    ("xcode", "Xcode", r"xcode", ()),
    ("roblox", "Roblox", r"roblox", ()),
    ("discord", "Discord", r"discord", ()),
    ("unreal-engine", "Unreal Engine", r"unreal engine|unreal", ()),
    ("railway", "Railway", r"railway\.app|railway (?:app|deploy|deployments?|projects?|services?)|railway-mcp", ()),
    ("workday", "Workday", r"workday", ()),
    ("zotero", "Zotero", r"zotero", ()),
    ("draw-io", "draw.io", r"draw\.io|drawio|diagrams\.net", ()),
    ("mongodb", "MongoDB", r"mongodb|mongo", ()),
    ("terraform", "Terraform", r"terraform", ()),
    ("dbt", "dbt", r"dbt", ()),
    ("kicad", "KiCad", r"kicad", ()),
    ("mysql", "MySQL", r"mysql|mariadb", ()),
    ("excel", "Excel", r"excel|xlsx", ()),
    ("proxmox", "Proxmox", r"proxmox", ()),
    ("sap", "SAP", r"sap|s/4hana", ()),
    ("spotify", "Spotify", r"spotify", ()),
    ("whatsapp", "WhatsApp", r"whatsapp", ()),
    ("ollama", "Ollama", r"ollama", ()),
    ("angular", "Angular", r"angular", ()),
    ("microsoft-365", "Microsoft 365", r"microsoft 365|office 365|m365", ()),
    ("microsoft-teams", "Microsoft Teams", r"microsoft teams|ms teams", ()),
    ("ssh", "SSH", r"ssh", ()),
    ("elasticsearch", "Elasticsearch", r"elasticsearch|elastic", ()),
    ("comfyui", "ComfyUI", r"comfyui", ()),
    ("revit", "Revit", r"revit", ()),
    ("zillow", "Zillow", r"zillow", ()),
    ("arxiv", "arXiv", r"arxiv", ()),
    ("adobe", "Adobe", r"adobe|photoshop|illustrator|indesign|premiere pro|after effects|lightroom", ()),
    ("solidworks", "SolidWorks", r"solidworks", ()),
    ("anki", "Anki", r"anki", ()),
    ("google-cloud", "Google Cloud", r"google cloud|gcp", ()),
    ("sql-server", "SQL Server", r"sql server|mssql", ()),
    ("oracle", "Oracle", r"oracle database|oracle db|oracle cloud|oracle fusion|oracle erp|netsuite|oci", ()),
    ("youtube", "YouTube", r"youtube", ()),
    ("vercel", "Vercel", r"vercel", ()),
    ("bigquery", "BigQuery", r"bigquery", ()),
    ("redis", "Redis", r"redis", ()),
    ("sqlite", "SQLite", r"sqlite", ()),
    ("neo4j", "Neo4j", r"neo4j", ()),
    ("telegram", "Telegram", r"telegram", ()),
    ("twitter", "X (Twitter)", r"twitter|x\.com", ()),
    ("instagram", "Instagram", r"instagram", ()),
    ("tiktok", "TikTok", r"tiktok", ()),
    ("airtable", "Airtable", r"airtable", ()),
    ("asana", "Asana", r"asana", ()),
    ("trello", "Trello", r"trello", ()),
    ("datadog", "Datadog", r"datadog", ()),
    ("grafana", "Grafana", r"grafana", ()),
    ("puppeteer", "Puppeteer", r"puppeteer", ()),
    ("selenium", "Selenium", r"selenium", ()),
    ("firecrawl", "Firecrawl", r"firecrawl", ()),
    ("apify", "Apify", r"apify", ()),
    ("openai", "OpenAI", r"openai", ()),
    ("hugging-face", "Hugging Face", r"hugging face|huggingface", ()),
    ("pinecone", "Pinecone", r"pinecone", ()),
    ("qdrant", "Qdrant", r"qdrant", ()),
    ("dropbox", "Dropbox", r"dropbox", ()),
    ("onedrive", "OneDrive", r"onedrive", ()),
    ("s3", "Amazon S3", r"s3|amazon s3", ()),
    ("paypal", "PayPal", r"paypal", ()),
    ("twilio", "Twilio", r"twilio", ()),
    ("canva", "Canva", r"canva", ()),
    ("woocommerce", "WooCommerce", r"woocommerce", ()),
    ("amazon-seller", "Amazon Seller", r"amazon seller|seller central|amazon sp-api|sp-api", ()),
    ("ethereum", "Ethereum", r"ethereum|evm", ()),
    ("solana", "Solana", r"solana", ()),
    ("bitcoin", "Bitcoin", r"bitcoin|btc", ()),
    ("weather", "Weather", r"weather", ()),
    ("google-maps", "Google Maps", r"google maps", ()),
    ("pdf", "PDF", r"pdf|pdfs", ()),
    ("kafka", "Kafka", r"kafka", ()),
    ("jenkins", "Jenkins", r"jenkins", ()),
    ("github-actions", "GitHub Actions", r"github actions", ()),
    ("prometheus", "Prometheus", r"prometheus", ()),
    ("pagerduty", "PagerDuty", r"pagerduty", ()),
]
MIN_TOPIC = 5


def topic_matches(rows, pattern):
    import re
    rx = re.compile(r"(?<![a-z0-9])(" + pattern + r")(?![a-z0-9])")
    return [x for x in rows if rx.search(" ".join([x.get("title") or "", x.get("description") or "", x.get("keywords") or "", (x.get("name") or "").split("/", 1)[-1]]).lower())]


def topic_index(listed_all, ext_all):
    """(made, by_name): the product hubs write_topics builds, as (slug, label, n), and for each server name the
    hubs that list it, so server pages can link only to hub URLs that exist."""
    made, by_name = [], {}
    for slug, label, pattern, _vendors in TOPICS:
        hits = topic_matches(listed_all, pattern) + topic_matches(ext_all, pattern)
        if len(hits) < MIN_TOPIC:
            continue
        made.append((slug, label, len(hits)))
        for x in hits:
            by_name.setdefault(x.get("name") or "", []).append((slug, label, len(hits)))
    return made, by_name


DOMAIN_TLDS = ("com", "io", "ai", "dev", "app", "so", "co", "net", "org", "sh", "tech", "cloud")


def vendor_verified(rows, slug):
    """(server, how) for servers whose registry namespace belongs to the product itself. The registry grants
    com.example(.*) only to whoever proves control of example.com (DNS or HTTP), and io.github.<org> only to an
    owner of that GitHub organization, so both are ownership facts we can state."""
    key = slug.replace("-", "")
    out = []
    for x in rows:
        ns = (x.get("name") or "").split("/", 1)[0].lower().split(".")
        if ns[:2] == ["io", "github"] and len(ns) == 3 and ns[2].replace("-", "") == key:
            out.append((x, "github"))
        elif ns[:2] != ["io", "github"] and len(ns) >= 2 and ns[0] in DOMAIN_TLDS and ns[1].replace("-", "") == key:
            out.append((x, "domain"))
    return out


def _repo(x):
    r = x.get("repository")
    r = (r.get("url") if isinstance(r, dict) else r) or ""
    return r.lower().rstrip("/").removesuffix(".git")


def most_downloaded(rows, n=5):
    return sorted((x for x in rows if (x.get("npm_weekly") or 0) > 0), key=lambda x: (x["npm_weekly"], x["name"]), reverse=True)[:n]


def most_starred(rows, n=5):
    """One entry per source repository: (server, stars, servers sharing the repo). Stars belong to the
    repository, so a monorepo appears once, represented by its most-downloaded (then newest) server."""
    groups = {}
    for x in rows:
        stars, key = (x.get("github") or {}).get("stars"), _repo(x)
        if isinstance(stars, int) and stars > 0 and key:
            groups.setdefault(key, []).append(x)
    best = []
    for key, xs in groups.items():
        rep = max(xs, key=lambda x: (x.get("npm_weekly") or 0, x.get("updated_at") or "", x["name"]))
        best.append((rep, rep["github"]["stars"], len(xs)))
    return sorted(best, key=lambda t: (t[1], t[0]["name"]), reverse=True)[:n]


def used_section(label, rows):
    dl, st = most_downloaded(rows), most_starred(rows)
    if not dl and not st:
        return ""
    li = lambda x, note: (f'<li><a href="/s/{esc(x["slug"])}">{esc(dn(x))}</a> '
                          f'<span class="ns">{esc(x["name"])}</span> <span class="used-n">{esc(note)}</span></li>')
    out = f'<section class="d-card" id="most-used"><h2 class="d-h">Most used {esc(label)} MCP servers</h2>'
    if dl:
        out += ('<h3 class="used-h">Most downloaded on npm</h3><ol class="used">'
                + "".join(li(x, f'{x["npm_weekly"]:,} downloads in the week to {x.get("npm_fetched") or "the snapshot"}') for x in dl) + "</ol>")
    if st:
        out += ('<h3 class="used-h">Most-starred source repositories</h3><ol class="used">'
                + "".join(li(x, f'{stars:,} GitHub stars on {(x.get("github") or {}).get("fetched") or "the snapshot"}'
                             + (f" · repository shared by {k} servers here" if k > 1 else "")) for x, stars, k in st) + "</ol>")
    return out + '<p class="run-note">Downloads are credited to the server that owns the npm package. Stars belong to a repository, so a repository shared by several servers is listed once. Popularity is not a quality or safety review.</p></section>'


def topic_faq(label, slug, day, listed, ext, remote, verified, rows):
    """(question, answer html, answer text). Every answer is a count or a fact from this snapshot."""
    n = len(listed) + len(ext)
    link = lambda x: f'<a href="/s/{esc(x["slug"])}">{esc(x["name"])}</a>'
    out = [(f"How many {label} MCP servers are there?",
            f"{n:,} servers in the official MCP registry mention {esc(label)} as of {esc(day)}: {len(listed):,} updated in the last 30 days and {len(ext):,} in the 31–120 days before that.",
            f"{n:,} servers in the official MCP registry mention {label} as of {day}: {len(listed):,} updated in the last 30 days and {len(ext):,} in the 31–120 days before that.")]
    if verified:
        how = {"domain": "a registry namespace tied to the vendor's domain, which the registry grants only after the publisher proves control of that domain",
               "github": "the vendor's GitHub organization namespace, which the registry grants only to an owner of that organization"}
        kinds = sorted({k for _, k in verified})
        names = ", ".join(x["name"] for x, _ in verified[:3])
        lead = f"{len(verified)} matching server{'s are' if len(verified) > 1 else ' is'} published under " + " or ".join(how[k] for k in kinds)
        out.append((f"Is there an official {label} MCP server?",
                    esc(lead) + ": " + ", ".join(link(x) for x, _ in verified[:3]) + ". Confirm on the vendor's own documentation before connecting.",
                    f"{lead}: {names}."))
    else:
        out.append((f"Is there an official {label} MCP server?",
                    f"None of the {n:,} matching servers is published under a registry namespace tied to a {esc(label)} domain or GitHub organization as of {esc(day)}. "
                    "A vendor may publish its server outside the registry, so check its documentation; the servers here come from other publishers.",
                    f"None of the {n:,} matching servers is published under a registry namespace tied to a {label} domain or GitHub organization as of {day}. A vendor may publish its server outside the registry."))
    dl, st = most_downloaded(rows, 1), most_starred(rows, 1)
    if dl or st:
        parts_h, parts_t = [], []
        if dl:
            x = dl[0]; w = f'{x["npm_weekly"]:,} npm downloads in the week to {x.get("npm_fetched") or day}'
            parts_h.append(f"By npm downloads, {link(x)} ({esc(w)})"); parts_t.append(f"By npm downloads, {x['name']} ({w})")
        if st:
            x, stars, _ = st[0]; w = f"{stars:,} GitHub stars"
            parts_h.append(f"by GitHub stars, {link(x)} ({esc(w)})"); parts_t.append(f"by GitHub stars, {x['name']} ({w})")
        out.append((f"Which {label} MCP server is most used?",
                    "; ".join(parts_h) + ". Popularity is a signal, not a quality or safety review.",
                    "; ".join(parts_t) + ". Popularity is a signal, not a quality or safety review."))
    out.append((f"Are {label} MCP servers local or remote?",
                f"{remote:,} of the {n:,} are remote (hosted by the publisher and reached over HTTP); the rest run locally over stdio. See <a href=\"/guides/local-vs-remote-mcp-servers/\">local vs remote MCP servers</a>.",
                f"{remote:,} of the {n:,} are remote (hosted by the publisher and reached over HTTP); the rest run locally over stdio."))
    out.append((f"How do I add a {label} MCP server to Claude, Cursor or Codex?",
                "Open the server's page: it shows the exact command or JSON for Claude Code, Claude Desktop, Cursor, Codex, Gemini CLI, OpenCode and ChatGPT, generated from the publisher's registry entry. "
                "The <a href=\"/guides/\">setup guides</a> explain each app.",
                "Open the server's page on getmcpindex: it shows the exact command or JSON for Claude Code, Claude Desktop, Cursor, Codex, Gemini CLI, OpenCode and ChatGPT, generated from the publisher's registry entry."))
    return out


def vendor_row(x, prefixes):
    tag = '<span class="new">Vendor namespace</span> ' if any((x.get("name") or "").lower().startswith(p) for p in prefixes) else ""
    return row(x).replace("<h3>", "<h3>" + tag, 1) if tag else row(x)


def _topic_body(label, rows, faq_html):
    """The Concept D product hub: a count, a quick answer, most-used bars, then newest rows."""
    short = "Postgres" if label == "PostgreSQL" else label.split()[0]
    ranked = sorted(rows, key=lambda x: -(x.get("npm_weekly") or 0))
    newest = indexable_first(sorted(rows, key=lambda x: str(x.get("updated_at") or x.get("updated") or ""), reverse=True))
    n = len(rows)

    def kind(x):
        remote = x.get("transport") == "Remote"
        return ("Remote · HTTP" if remote else "Local · stdio"), (" b-ok" if remote else "")

    def auth(x):
        if x.get("auth_badge"):
            lock = shell.ICON_LOCK.replace("7.5-2", "8 0v4")
            tone = "b-warn"
            return f'<span class="badge {tone}">{lock}{esc(x["auth_badge"])}</span>'
        if x.get("no_auth"):
            return f'<span class="badge b-ok">{shell.ICON_LOCK}No auth</span>'
        return ""

    def rank(i, x, lead):
        weekly = int(x.get("npm_weekly") or 0)
        width = max(3, round(100 * weekly / lead)) if lead else 3
        label_k, klass = kind(x)
        cmd = install_command(x)
        button = (f'<button class="cbtn copy" type="button" data-copy="{esc(cmd)}" aria-label="Copy install for {esc(dn(x))}">'
                  f'{shell.ICON_COPY}Install</button>') if cmd else f'<span class="cbtn cbtn-slot" aria-hidden="true">{shell.ICON_COPY}Install</span>'
        return (f'<div class="rank"><span class="no{" top" if i <= 3 else ""}">{i:02d}</span>'
                f'<div style="min-width:0"><div class="chips" style="align-items:center"><a class="rk-name" href="/s/{esc(x.get("slug") or "")}"><b>{esc(dn(x))}</b></a>'
                f'<span class="badge{klass}">{esc(label_k)}</span>{auth(x)}</div>'
                f'<p class="d">{esc(x.get("description") or "")}</p><div class="bar"><i style="width:{width}%"></i></div></div>'
                f'<div class="hide-m mono dim" style="font-size:12px">{esc(x.get("name") or "")}</div>'
                f'<div class="r"><span><span class="big">{weekly:,}</span> <span class="dim" style="font-size:13px">/wk</span></span>{button}</div></div>')

    lead_n = max((int(x.get("npm_weekly") or 0) for x in ranked), default=1) or 1
    top = ranked[0] if ranked else None
    local = next((x for x in ranked if x.get("transport") != "Remote" and x is not top), None)
    readonly = [x for x in ranked if "read-only" in (x.get("description") or "").lower()][:2]
    answer = ""
    if top and int(top.get("npm_weekly") or 0):
        answer = (f'The most-used {esc(short)}-capable MCP server this week is <b>{esc(dn(top))}</b> '
                  f'({esc(top.get("name") or "")}, {int(top.get("npm_weekly") or 0):,} npm installs).')
        # Only when the top pick is hosted, and only a local server someone installed this week.
        if local and top.get("transport") == "Remote" and int(local.get("npm_weekly") or 0):
            owner = (local.get("name") or "").split("/")[0].split(".")[-1]
            answer += (f' The most-used local (stdio) option is <b>{esc(dn(local))}</b> '
                       f'({esc(owner)}, {int(local.get("npm_weekly") or 0):,}/wk).')
    elif newest:
        answer = (f'None of the {n:,} servers recorded npm installs this week; the newest is '
                  f'<b>{esc(dn(newest[0]))}</b> ({esc(newest[0].get("name") or "")}).')
    if answer and len(readonly) >= 2:
        answer += (f' For production data, pick a read-only server like <b>{esc(dn(readonly[0]))}</b> '
                   f'or <b>{esc(dn(readonly[1]))}</b>.')
    def srow(x):
        label_k, klass = kind(x)
        when = str(x.get("updated_at") or x.get("updated") or "")[:10]
        return (f'<a class="row" href="/s/{esc(x.get("slug") or "")}"><div class="nm"><b>{esc(dn(x))}</b>'
                f'<span class="id">{esc(x.get("name") or "")}</span><p>{esc(x.get("description") or "")}</p></div>'
                f'<div class="meta hide-m">{esc(x.get("category") or "")}</div>'
                f'<div class="meta chips"><span class="badge{klass}">{esc(label_k)}</span></div>'
                f'<div class="meta r n dim" style="font-size:13px">{esc(when)}</div></a>')
    return (f'<div class="fold"><div style="margin-top:20px;max-width:860px"><span class="kicker">Product hub</span>'
            f'<h1>{esc(label)} MCP servers</h1>'
            f'<p class="lead" style="margin-top:14px">{n:,} servers in the official registry mention {esc(label)}. Most-used first, then indexable servers, then newest.</p></div>'
            f'<div class="answer" style="margin-top:24px"><div class="lbl"><span class="dot"></span>Quick answer</div><p>{answer}</p></div>'
            f'<div class="sec" style="padding-top:40px"><div class="sec-h"><div><h2>Most used</h2></div></div><div class="list">'
            + "".join(rank(i, x, lead_n) for i, x in enumerate(ranked[:2], 1)) + "</div></div>"
            f'<div class="sec" style="padding-top:40px"><div class="sec-h"><div><h2>All {n:,}, indexable servers first</h2></div></div><div class="list">'
            + "".join(srow(x) for x in newest[:12]) + "</div></div>"
            + faq_html + "</div>")


def _topic_notes(intro, used_html, vendor=False):
    tag = '<span class="new">Vendor namespace</span>' if vendor else ""
    return f'<div class="prose" style="margin-top:28px">{tag}{intro}{used_html}</div>'


def write_topics(static, data):
    shell.bind(data)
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
        verified = vendor_verified(listed + ext, slug)
        seen = {x["name"] for x, _ in verified}
        # curated vendor prefixes (e.g. io.github.microsoft/playwright) count too, labelled by namespace type
        verified += [(x, "github" if x["name"].lower().startswith("io.github.") else "domain") for x in own if x["name"] not in seen]
        remote = sum(1 for x in listed + ext if x.get("transport") == "Remote")
        url = f"{SITE}/servers/{slug}/"
        title = next(t for t in (f"{label} MCP Server: URL, Setup & {n:,} Options" + shell.SUFFIX, f"{label} MCP Servers ({n:,})" + shell.SUFFIX, f"{label} MCP Servers" + shell.SUFFIX, f"{label} MCP Servers") if len(t) <= 60)
        desc = clamp(f"{n:,} {label} MCP servers in the official MCP registry as of {day}, {remote:,} of them remote, with install commands or endpoints and update dates for each.")
        own_txt = (" Published under the vendor's own registry namespace: " + ", ".join(f'<a href="/s/{esc(x["slug"])}">{esc(x["name"])}</a>' for x in own[:3]) + ".") if own else ""
        intro = (f'<p class="d-desc"><strong>As of {esc(day)}, {n:,} servers in the official MCP registry mention {esc(label)}</strong>: '
                 f'{len(listed):,} updated in the last 30 days and {len(ext):,} updated 31–120 days ago; {remote:,} are remote (hosted).{own_txt} '
                 'Entries are publisher declarations, listed newest registry update first; check each publisher before connecting.</p>')
        used_html = used_section(label, listed + ext)
        used = [x for x in most_downloaded(listed + ext)] + [x for x, _, _ in most_starred(listed + ext)]
        faq = topic_faq(label, slug, day, listed, ext, remote, verified, listed + ext)
        faq_html = ('<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
                    + "".join(f'<h3 class="faq-q">{esc(q)}</h3><p class="faq-a">{a_html}</p>' for q, a_html, _ in faq) + "</section>")
        body = _topic_body(label, listed + ext, faq_html) + _topic_notes(intro, used_html, bool(own))
        items = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{label} MCP servers", "numberOfItems": n,
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/s/{x['slug']}", "name": dn(x)} for i, x in enumerate(list({x["name"]: x for x in used + listed + ext}.values())[:100])]}
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": t}} for q, _, t in faq]}
        crumbs = [("Home", SITE + "/"), ("Product hubs", SITE + "/servers/"), (label, url)]
        made.append((slug, label, n))
        dest = static / "servers" / slug / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page(title, desc, url, crumbs, body, [items, faq_ld]))
        urls.append((url, day))
    # Remote hub
    rem = [x for x in listed_all if x.get("transport") == "Remote"]
    rem_ext = [x for x in ext_all if x.get("transport") == "Remote"]
    url = f"{SITE}/remote/"
    desc = clamp(f"{len(rem):,} remote (hosted) MCP servers updated in the last 30 days in the official MCP registry as of {day}, each with its declared endpoint and update date.")
    body = (f'<h1>Remote MCP servers</h1><p class="d-desc"><strong>As of {esc(day)}, {len(rem):,} of the {len(listed_all):,} listed servers in the official MCP registry are remote</strong> '
            f'— hosted by the publisher and reached over HTTP instead of installed locally. Another {len(rem_ext):,} remote servers were updated 31–120 days ago. '
            'Endpoints are publisher declarations; authentication and availability are not independently checked.</p>'
            f'<section class="d-card" id="recent"><h2 class="d-h">Newest remote servers <span class="d-h-n">{len(rem):,}</span></h2><div class="rows">{ads.feed(row(x) for x in rem[:LISTED_CAP])}</div></section>')
    items = {"@context": "https://schema.org", "@type": "ItemList", "name": "Remote MCP servers", "numberOfItems": len(rem),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/s/{x['slug']}", "name": dn(x)} for i, x in enumerate(rem[:100])]}
    dest = static / "remote" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page(f"Remote MCP Servers: {len(rem):,} Hosted URLs ({day[:4]})" + shell.SUFFIX, desc, url, [("Home", SITE + "/"), ("Remote servers", url)], body, [items]))
    urls.append((url, day))
    # Topics index
    links = "".join(f'<a class="chip" href="/servers/{s}/">{esc(l)}<span class="n">{n:,}</span></a>' for s, l, n in sorted(made, key=lambda m: (-m[2], m[1].lower())))
    body = (f'<h1>MCP servers by product</h1><p class="d-desc"><strong>As of {esc(day)}, {len(made)} products each have at least {MIN_TOPIC} servers in the official MCP registry.</strong> '
            'Each page lists every server that names the product, newest first, and marks entries published under the vendor\'s own namespace.</p>'
            f'<section class="d-card"><div class="filters">{links}<a class="chip" href="/remote/">Remote servers</a><a class="chip" href="/categories/">All categories</a></div></section>'
            '<p class="run-note">Registry-wide numbers, week by week: <a href="/state-of-mcp/">State of the MCP registry</a>. Maintainers can add the <a href="/badge/">getmcpindex README badge</a>.</p>')
    tdesc = clamp(f"MCP servers grouped by product as of {day}: GitHub, PostgreSQL, Playwright, Figma, Jira, Notion, Supabase, Slack and more, from the official MCP registry.")
    dest = static / "servers" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page("MCP Servers by Product" + shell.SUFFIX, tdesc, SITE + "/servers/", [("Home", SITE + "/"), ("Topics", SITE + "/servers/")], body))
    urls.append((SITE + "/servers/", day))
    return urls


def _stats_tables(body):
    """Scrollable, aligned stats tables: numbers right-aligned in mono, shares drawn as bars."""
    import re
    body = body.replace('<table class="stats">', '<div class="tbl-wrap"><table class="stats">').replace("</table>", "</table></div>")
    body = re.sub(r"<th>(Records|Servers|Share)</th>", r'<th scope="col" class="num">\1</th>', body)
    body = body.replace("<th>", '<th scope="col">')
    body = re.sub(r"<td>([\d,.]+)%</td>",
                  lambda m: f'<td class="num share"><span class="sh" aria-hidden="true"><i style="width:{min(100.0, float(m.group(1).replace(",", ""))):.1f}%"></i></span>{m.group(1)}%</td>', body)
    body = re.sub(r"<td>([\d,]+)</td>", r'<td class="num">\1</td>', body)
    a, b = body.index('<section class="d-card" id="lifecycle">'), body.rindex("</section>") + len("</section>")
    return body[:a] + '<div class="stats-grid">' + body[a:b] + "</div>" + body[b:]


def write_stats(static, data):
    """/stats/ and /stats.json: dated counts from the completed registry traversal."""
    import collections
    shell.bind(data)
    static = pathlib.Path(static)
    day, at = data["generated_date"], data["generated_at"]
    rows, ext = data["servers"], data.get("extended") or []
    listed = data["server_count"] if isinstance(data.get("server_count"), int) else len(rows)
    remote = data["remote_count"] if isinstance(data.get("remote_count"), int) else sum(1 for x in rows if x.get("transport") == "Remote")
    local = data["local_count"] if isinstance(data.get("local_count"), int) else sum(1 for x in rows if x.get("transport") == "Local")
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
    dd = "".join(f"<tr><td><time datetime=\"{d}\">{esc(shell.human_day(d))}</time></td><td>{by_day[d]:,}</td></tr>" for d in reversed(days[-14:]))
    total = data["registry_records"]
    lede = (f"As of {day}, the official MCP registry holds {total:,} latest-version server records. {listed:,} ({pct(listed, total)}) are active and were updated in the last 30 days; "
            f"{data['outside_window_count']:,} are active but quieter, {data['deprecated_count']:,} are deprecated and {data['deleted_count']:,} deleted. "
            f"Of the recently updated servers, {pct(remote, listed)} are remote (hosted) and {data['new_this_week']:,} were first published in the last 7 days.")
    cat_pairs = [[c, n] for c, n in cats if c != "Other"]
    constellation = ('<div class="sec" style="padding-top:32px"><div class="sec-h"><div><h2>The MCP ecosystem, mapped</h2>'
                     '<p>Each dot is 10 live servers, clustered by category. Drag to orbit, tap a cluster to open it.</p></div>'
                     '<span class="badge b-ai hide-m">WebGL · static image fallback</span></div>'
                     '<div class="gl"><canvas id="eco" aria-label="Constellation of listed MCP servers grouped by category"></canvas></div></div>'
                     f'<script>window.GL_CATS={json.dumps(cat_pairs, separators=(",", ":"))};</script>')
    tiles = (f'<div style="margin-top:24px"><div class="grid g4 m2">'
             f'<div class="card stat"><div class="v">{total:,}</div><div class="k">Registry records</div></div>'
             f'<div class="card stat"><div class="v">{pct(listed, total)}</div><div class="k">Updated in 30 days</div></div>'
             f'<div class="card stat"><div class="v">{pct(remote, listed)}</div><div class="k">Remote (of live)</div></div>'
             f'<div class="card stat"><div class="v">{data["new_this_week"]:,}</div><div class="k">New in 7 days</div></div></div></div>')
    body = (f'<div class="fold"><div style="margin-top:20px;max-width:860px"><span class="kicker">State of the MCP registry · {esc(shell.human_day(day))}</span>'
            f'<h1>{total:,} servers. <em>{listed:,} alive</em> this month.</h1>'
            f'<p class="lead" style="margin-top:14px">From a complete traversal of the official registry API, finished {esc(shell.human_at(at))}. Machine-readable at <span class="ic">/stats.json</span>.</p></div>'
            + tiles + constellation
            + f'<p class="d-desc" id="summary"><strong>{esc(lede)}</strong></p></div>'
            + f'<p class="run-note">Snapshot <time datetime="{esc(at)}">{esc(shell.human_at(at))}</time>, from a complete cursor traversal of the official registry API. Machine-readable: <a href="/stats.json">/stats.json</a>. Refreshed daily. Citable weekly figures with a permalink per week: <a href="/state-of-mcp/">State of the MCP registry</a>.</p>'
            '<section class="d-card" id="lifecycle"><h2 class="d-h">Registry records by status</h2><table class="stats"><thead><tr><th>Status</th><th>Records</th><th>Share</th></tr></thead><tbody>'
            + "".join(f"<tr><td>{esc(k)}</td><td>{v:,}</td><td>{pct(v, total)}</td></tr>" for k, v in [("Active, updated in last 30 days", listed), ("Active, not updated in 30 days", data["outside_window_count"]), ("Deprecated", data["deprecated_count"]), ("Deleted", data["deleted_count"])])
            + '</tbody></table></section>'
            f'<section class="d-card" id="transport"><h2 class="d-h">How recently updated servers connect</h2><table class="stats"><thead><tr><th>Transport</th><th>Servers</th><th>Share</th></tr></thead><tbody>{tr}</tbody></table></section>'
            f'<section class="d-card" id="packages"><h2 class="d-h">Package registries declared</h2><table class="stats"><thead><tr><th>Registry</th><th>Servers</th></tr></thead><tbody>{rg}</tbody></table></section>'
            f'<section class="d-card" id="categories"><h2 class="d-h">Servers by category</h2><table class="stats"><thead><tr><th>Category</th><th>Servers</th><th>Share</th></tr></thead><tbody>{ct}</tbody></table></section>'
            f'<section class="d-card" id="new"><h2 class="d-h">New servers per day (first published)</h2><table class="stats"><thead><tr><th>Date</th><th>Servers</th></tr></thead><tbody>{dd}</tbody></table></section>')
    body = _stats_tables(body)
    url = SITE + "/stats/"
    desc = clamp(f"MCP registry statistics as of {day}: {total:,} server records, {listed:,} updated in 30 days, {pct(remote, listed)} remote, new servers per day and counts by category.")
    dataset = {"@context": "https://schema.org", "@type": "Dataset", "name": "MCP registry daily statistics", "description": lede, "url": url,
               "dateModified": at, "creator": {"@type": "Organization", "name": "Kymata Labs", "url": "https://kymatalabs.com/"},
               "isBasedOn": "https://registry.modelcontextprotocol.io/", "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/stats.json"}],
               "license": SITE + "/terms/#reuse"}
    dest = static / "stats" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    html_page = page(f"MCP Server Stats {day[:4]}: {listed:,} Servers Tracked" + shell.SUFFIX, desc, url, [("Home", SITE + "/"), ("Registry statistics", url)], body, [dataset])
    html_page = html_page.replace("</body>", '<script src="/gl.js" defer></script><script defer>document.addEventListener("DOMContentLoaded",function(){if(window.glEco)glEco("eco");});</script></body>')
    dest.write_text(html_page)
    return [(url, day)]
