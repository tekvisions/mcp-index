"""/ai/ (AI & developer access) and the machine-readable files it lists.

Everything here is generated from the snapshot on every build, so counts and dates
match the pages. A file is only listed on /ai/ if this module (or the build) writes it;
tests/test_ai_page.py checks that every listed path exists in the package.
"""
import datetime, html, json, pathlib, re

import hubs, shell
from build_data import category_slug, indexable, INDEX_DESCRIPTION, INDEX_NPM, INDEX_STARS, STRONG_NPM, STRONG_STARS

SITE = hubs.SITE
esc = hubs.esc

BOTS = ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot",
        "Perplexity-User", "Google-Extended", "Googlebot", "Bingbot", "Applebot", "Applebot-Extended", "Amazonbot",
        "Meta-ExternalAgent", "cohere-ai", "CCBot", "DuckDuckBot")

# Sister products with their own /ai pages (same table as the other Kymata Labs sites).
SUITE = (("getmcpindex", "getmcpindex.com", "Searchable directory of the official MCP registry with one-line installs."),
         ("Kymata Health", "kymatahealth.com", "Evidence-based health publication: supplements, health hubs, telehealth comparisons and calculators."),
         ("CalcMyCompound", "www.calcmycompound.com", "Compound interest visualization."),
         ("PercentEase", "www.percentease.com", "Percentage calculator."),
         ("BMI Calc Now", "www.bmicalcnow.com", "BMI calculator with classification breakdowns."),
         ("Verse Made Simple", "www.versemadesimple.com", "KJV search with a modern-English reading layer."),
         ("Social Signal Playbook", "socialsignalplaybook.com", "Editorial analysis of content and platform change."),
         ("CrowLingo", "crowlingo.org", "American crow vocal atlas. AI audio maps, not a translation dictionary."),
         ("Keyspoken", "keyspoken.com", "On-device dictation for iPhone. Speech becomes text on the phone."),
         ("Kymata Labs", "www.kymatalabs.com", "Parent studio. Portfolio, research, and company AI page."))


def files(day):
    """(path, what it is) for every machine-readable file. Order is the order on /ai/."""
    return (
        ("/robots.txt", "Crawl policy (RFC 9309): every search, AI and training crawler is allowed on all content, with content signals search=yes, ai-input=yes, ai-train=yes. Points at the sitemap."),
        ("/sitemap.xml", "Sitemap index: every indexable page with its last-modified date (server pages use their registry update date)."),
        ("/llms.txt", "Compact guide for language models: what the index is, routes, how to cite, categories and limits."),
        ("/llms-full.txt", "Every listed server on one line: title, page, registry name, description, transport, package, version and update date."),
        ("/llms-full/index.txt", "The same lines as llms-full.txt split into one file per category, listed with their sizes."),
        ("/feed.json", "JSON Feed 1.1 of the most recently updated servers."),
        ("/rss.xml", "RSS 2.0 of the same updates."),
        ("/schema-feed.json", "schema.org DataFeed (JSON-LD) of the hub pages: categories, product hubs, guides and stats, with dates."),
        ("/data.json", "The listed servers as JSON (name, title, description, category, transport, dates, stars), plus category counts and this week's most installed."),
        ("/stats.json", "Dated registry counts by status, transport, package registry, namespace, category and day."),
        ("/snapshot.json", "Provenance of this snapshot: source endpoint, filters, pages traversed, record counts and SHA-256 of the source records."),
        ("/openapi.yaml", "OpenAPI 3.1 description of the read-only JSON files above (static GET, no auth)."),
        ("/manifest.webmanifest", "Web app manifest: name, icon and theme."),
        ("/.well-known/ai.json", "One-file summary for AI systems: what the index is, counts, every file, crawl and citation policy."),
        ("/ai.json", "The same summary as /.well-known/ai.json, plus the read-only search and GLM helper endpoints."),
        ("/.well-known/tdmrep.json", "W3C TDM Reservation Protocol: text and data mining rights are not reserved for any path (tdm-reservation 0)."),
        ("/.well-known/security.txt", "RFC 9116 security contact, expiry and canonical location."),
        ("/ai.txt", "One-paragraph statement of what the index is and is not."),
        ("/badge/{slug}.svg", "Embeddable rank badge for listed servers."),
    )


def _counts(data):
    rows = data["servers"]
    cats = {c: n for c, n in (data.get("category_counts") or {}).items()}
    return {
        "listed": len(rows),
        "records": data.get("registry_records"),
        "indexable": sum(1 for x in rows + (data.get("extended") or []) if indexable(x)),
        "remote": sum(1 for x in rows if x.get("transport") == "Remote"),
        "local": sum(1 for x in rows if x.get("transport") == "Local"),
        "categories": len([c for c in cats if c != "Other"]),
    }


def ld_types(static, extra=("SoftwareApplication",)):
    """schema.org types actually present on the built pages (server pages are rendered by the function)."""
    seen = set(extra)
    for p in pathlib.Path(static).rglob("*.html"):
        seen.update(re.findall(r'"@type":\s*"([A-Za-z]+)"', p.read_text(errors="ignore")))
    return sorted(seen - {"ListItem", "Question", "Answer", "EntryPoint", "DataDownload", "SearchAction"})


def write(static, data, hub_urls, recency_days, indexable_days, min_description):
    shell.bind(data)
    static = pathlib.Path(static)
    day, at = data["generated_date"], data["generated_at"]
    c = _counts(data)
    guides = sorted(p.parent.name for p in (static / "guides").glob("*/index.html"))
    products = sorted(p.parent.name for p in (static / "servers").glob("*/index.html"))
    cats = sorted(((c_, n) for c_, n in (data.get("category_counts") or {}).items() if c_ != "Other"), key=lambda x: -x[1])
    _llms_split(static, data, day)
    _schema_feed(static, hub_urls, day)
    _openapi(static, day)
    (static / ".well-known").mkdir(exist_ok=True)
    (static / ".well-known/tdmrep.json").write_text(json.dumps([{"location": "/", "tdm-reservation": 0}], indent=2) + "\n")
    expires = (datetime.date.fromisoformat(day) + datetime.timedelta(days=180)).isoformat()
    (static / ".well-known/security.txt").write_text(
        f"Contact: mailto:{shell.CONTACT}\nExpires: {expires}T00:00:00Z\nPreferred-Languages: en\nCanonical: {SITE}/.well-known/security.txt\n")
    (static / "manifest.webmanifest").write_text(json.dumps({
        "id": "/", "name": shell.BRAND, "short_name": shell.BRAND, "description": shell.TAGLINE, "lang": "en",
        "start_url": "/", "scope": "/", "display": "standalone", "background_color": shell.THEME_DARK, "theme_color": shell.THEME_DARK,
        "icons": [{"src": "/favicon.svg", "type": "image/svg+xml", "sizes": "any"}],
        "categories": ["developer", "utilities", "reference"]}, indent=2) + "\n")
    (static / "robots.txt").write_text(_robots())
    listed = files(day)
    describe = (f"getmcpindex is a searchable directory of the official Model Context Protocol registry from {shell.ORG}: "
                f"{c['listed']:,} servers the registry marks active and updated within the last {recency_days} days, "
                f"out of {c['records']:,} registry records, with transports, packages, endpoints and a one-line install for common AI apps. "
                f"It is rebuilt every day from a complete traversal of the registry.")
    (static / ".well-known/ai.json").write_text(json.dumps({
        "version": "1.0", "generated": day,
        "site": {"name": shell.BRAND, "url": SITE, "tagline": shell.TAGLINE, "description": describe,
                 "type": "Directory of Model Context Protocol servers", "language": "en"},
        "organization": {"name": shell.ORG, "url": "https://www.kymatalabs.com", "email": shell.CONTACT},
        "counts": {"listedServers": c["listed"], "registryRecords": c["records"], "indexablePages": c["indexable"],
                   "remoteServers": c["remote"], "localServers": c["local"], "categories": c["categories"],
                   "setupGuides": len(guides), "productHubs": len(products)},
        "source": {"name": "Official MCP registry", "url": "https://registry.modelcontextprotocol.io/", "snapshot": at},
        "files": [{"path": p, "url": SITE + p, "description": d} for p, d in listed],
        "crawlPolicy": {"allAICrawlers": True, "training": True, "searchAugmentation": True, "robots": SITE + "/robots.txt"},
        "citation": {"preferred": "Cite the server's page URL (https://getmcpindex.com/s/<slug>), its registry name and the snapshot date shown on the page.",
                     "limits": "Listings are what publishers declare in the registry. getmcpindex does not run, test or certify servers."},
        "search": {"path": "/api/search", "method": "GET", "query": "q", "description": "Read-only JSON search of the listed catalog."},
        "assist": {"stack": {"path": "/api/ai/stack", "method": "POST"}, "config": {"path": "/api/ai/config", "method": "POST"},
                   "model": "accounts/fireworks/routers/glm-5p3-flash-us", "env": "FIREWORKS_API_KEY",
                   "baseUrl": "https://us.api.fireworks.ai/inference/v1",
                   "fallback": "When FIREWORKS_API_KEY is unset or the call fails, answers are chosen only from this catalog. Unknown slugs are dropped."},
        "positioning": "the searchable official MCP registry",
        "aiPage": SITE + "/ai/"}, indent=2) + "\n")
    (static / "ai.json").write_text((static / ".well-known/ai.json").read_text())
    privacy = _privacy()
    (static / "privacy.html").write_text(privacy)
    (static / "privacy").mkdir(exist_ok=True)
    (static / "privacy" / "index.html").write_text(privacy)
    body = _page(data, c, cats, guides, products, listed, ld_types(static), recency_days, indexable_days, min_description, describe)
    (static / "ai").mkdir(exist_ok=True)
    (static / "ai/index.html").write_text(hubs.page(
        "AI & Developer Access" + shell.SUFFIX,
        f"Machine-readable files, JSON-LD types, the site directory, crawl policy and how to cite getmcpindex. Generated from the {day} snapshot.",
        SITE + "/ai/", [("Home", SITE + "/"), ("AI & developer access", SITE + "/ai/")], body,
        extra_ld=[{"@context": "https://schema.org", "@type": "WebPage", "name": "AI & developer access", "url": SITE + "/ai/",
                   "dateModified": day, "isPartOf": {"@type": "WebSite", "name": shell.BRAND, "url": SITE + "/"},
                   "publisher": {"@type": "Organization", "name": shell.ORG, "url": "https://www.kymatalabs.com"}}]))
    return [(SITE + "/ai/", day), (SITE + "/privacy/", day)]


PRIVACY_UPDATED = "2 December 2026"


def _previews(data):
    day = data.get("generated_date") or ""
    listed = data.get("server_count")
    if not isinstance(listed, int):
        rows = data.get("servers")
        listed = len(rows) if isinstance(rows, list) else 0
    records = data.get("registry_records") or listed
    return (
        ("/llms.txt", "text/plain", "# getmcpindex\n> Searchable index of the official MCP registry.\n> "
         f"{listed:,} active servers · snapshot {day}\n\n## Key pages\n- /best-mcp-servers/: ranked by npm installs\n- /stats/: registry state\n- /s/{{slug}}/: one page per server"),
        ("/llms-full.txt", "text/plain", "# getmcpindex: full\n## Playwright MCP\nid: io.github.microsoft/playwright-mcp\nruns: local (stdio) · auth: none\ninstall: npx -y @playwright/mcp\n…35,405 more"),
        ("/ai.json", "application/json", '{\n  "name": "getmcpindex",\n  "servers": ' + f"{listed}" + ',\n  "snapshot": "' + str(data.get("generated_at") or day).replace("+00:00", "Z") + '",\n  "search": "/?q={query}",\n  "openapi": "/openapi.yaml"\n}'),
        ("/openapi.yaml", "application/yaml", "openapi: 3.1.0\ninfo:\n  title: getmcpindex search\n  version: 1.0.0\npaths:\n  /:\n    get:\n      parameters:\n        - name: q\n          in: query"),
    )


def _privacy():
    lead = ('<div class="answer tp-lead"><div class="lbl"><span class="dot"></span>Summary</div>'
            '<p>No accounts, no cookies, no third-party requests. Your theme choice is saved in your browser\'s local storage and never leaves your device.</p></div>')
    sections = (
        ("store", "What we store", '<p>One local-storage key, <span class="ic">theme</span>, set to dark or light. Clear it anytime from your browser.</p>'),
        ("logs", "Server logs", "<p>Our host keeps standard request logs (IP, URL, time) for security, for a limited period.</p>"),
        ("ads", "Ads", '<p>Advertising is on hold. If it starts, this page will change first, and the ads will be labelled. See the <a href="/advertising/">advertising disclosure</a>.</p>'),
        ("contact", "Contact", f'<p>Questions about privacy: <a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a>, or see the <a href="/contact/">contact page</a>.</p>'),
    )
    body = hubs.trust_layout("Legal", "Privacy", "Short version: we don't track you.",
                             'By the Kymata Labs editorial team · Updated <time datetime="2026-12-01">Dec 1, 2026</time>', sections, lead=lead)
    return hubs.page(
        "Privacy" + shell.SUFFIX,
        "How getmcpindex handles request logs, the theme saved on your device, and advertising. No accounts, no cookies, and no third-party tracking requests.",
        SITE + "/privacy/", [("Home", SITE + "/"), ("Privacy", SITE + "/privacy/")], body)


def _robots():
    files = "\n".join(f"#   {SITE}{p}" for p in ("/llms.txt", "/llms-full.txt", "/.well-known/ai.json", "/openapi.yaml", "/ai/"))
    return (f"# getmcpindex robots.txt (RFC 9309). Every search, AI and training crawler is welcome on all content.\n"
            f"# Files for language models and agents:\n{files}\n\n"
            "User-agent: *\n# Content signals (contentsignals.org): search=yes, ai-input=yes, ai-train=yes\nAllow: /\n\n"
            + "".join(f"User-agent: {b}\n" for b in BOTS) + "Allow: /\n\n"
            f"Sitemap: {SITE}/sitemap.xml\n")


def _llms_split(static, data, day):
    """llms-full.txt, one file per category, plus an index with sizes."""
    full_path = static / "llms-full.txt"
    if not full_path.is_file():
        return
    full = full_path.read_text().splitlines()
    by = {}
    names = {x["name"]: x.get("category") or "Other" for x in data["servers"]}
    for line in full:
        m = re.match(r"- \[.*?\]\(.*?\): (\S+) — ", line)
        if m and m.group(1) in names:
            by.setdefault(names[m.group(1)], []).append(line)
    out = static / "llms-full"
    out.mkdir(exist_ok=True)
    entries = []
    for cat, lines in sorted(by.items(), key=lambda x: -len(x[1])):
        slug = category_slug(cat)
        text = (f"# getmcpindex: {cat} MCP servers\n\nSnapshot {data['generated_at']} from the official MCP registry; "
                f"{len(lines):,} servers in this category, newest registry update first. Publisher: {shell.ORG}. "
                f"Cite the server page URL and the snapshot date. Full list: {SITE}/llms-full.txt\n\n" + "\n".join(lines) + "\n")
        (out / f"{slug}.txt").write_text(text)
        entries.append(f"- [{cat}]({SITE}/llms-full/{slug}.txt) ({max(1, round(len(text.encode()) / 1024))} KB): {len(lines):,} servers")
    size = round((static / "llms-full.txt").stat().st_size / 1024)
    (out / "index.txt").write_text(
        f"# getmcpindex llms-full.txt by category\n> {SITE}/llms-full.txt ({size} KB) split into {len(entries)} smaller files with the same lines. "
        f"Fetch only the categories you need.\n\nLast updated: {day}. Categories are keyword-inferred from each server's name and description. "
        f"The short map is {SITE}/llms.txt.\n\n" + "\n".join(entries) + "\n")


def _schema_feed(static, hub_urls, day):
    items = [{"@type": "DataFeedItem", "dateModified": m, "item": {"@type": "WebPage", "url": u}} for u, m in hub_urls]
    (static / "schema-feed.json").write_text(json.dumps({
        "@context": "https://schema.org", "@type": "DataFeed", "name": "getmcpindex hub pages", "url": SITE + "/schema-feed.json",
        "dateModified": day, "publisher": {"@type": "Organization", "name": shell.ORG, "url": "https://www.kymatalabs.com"},
        "dataFeedElement": items}, indent=1) + "\n")


def _openapi(static, day):
    paths = {"/data.json": "Listed servers, category counts and this week's most installed",
             "/stats.json": "Dated registry counts", "/snapshot.json": "Snapshot provenance",
             "/feed.json": "JSON Feed 1.1 of recent updates", "/.well-known/ai.json": "Summary for AI systems"}
    lines = ["openapi: 3.1.0", "info:", "  title: getmcpindex static data", f"  version: '{day}'",
             "  description: Read-only JSON files regenerated daily from the official MCP registry. Static GET, no auth, no rate-limited API behind them.",
             f"  contact: {{name: {shell.ORG}, email: {shell.CONTACT}}}", "servers:", f"  - url: {SITE}", "paths:"]
    for p, s in paths.items():
        lines += [f"  {p}:", "    get:", f"      summary: {s}", "      responses:", "        '200':", "          description: OK",
                  "          content:", "            application/json: {}"]
    lines += ["  /api/search:", "    get:", "      summary: Read-only JSON search of the listed catalog", "      parameters:",
              "        - {name: q, in: query, required: true, schema: {type: string, maxLength: 200}}",
              "        - {name: limit, in: query, required: false, schema: {type: integer, maximum: 50}}",
              "      responses:", "        '200':", "          description: Matching servers", "          content:", "            application/json: {}"]
    lines += ["  /api/ai/stack:", "    post:", "      summary: Build a 3-server stack from the catalog. Uses Fireworks (FIREWORKS_API_KEY, default base https://us.api.fireworks.ai/inference/v1, default model accounts/fireworks/routers/glm-5p3-flash-us) when set, otherwise the catalog only.",
              "      responses:", "        '200':", "          description: Stack", "          content:", "            application/json: {}"]
    lines += ["  /api/ai/config:", "    post:", "      summary: Config note for one catalog server. Same GLM fallback rules as /api/ai/stack.",
              "      responses:", "        '200':", "          description: Config", "          content:", "            application/json: {}"]
    lines += ["  /badge/{slug}.svg:", "    get:", "      summary: Rank badge for a listed server", "      parameters:",
              "        - {name: slug, in: path, required: true, schema: {type: string}}", "      responses:",
              "        '200':", "          description: OK", "          content:", "            image/svg+xml: {}"]
    (static / "openapi.yaml").write_text("\n".join(lines) + "\n")


def _page(data, c, cats, guides, products, listed, types, recency_days, indexable_days, min_description, describe):
    day = data["generated_date"]
    chapters = ("Identity", "Method", "Features", "Directory", "Files", "JSON-LD", "Tool suite", "Privacy", "Disclosure", "Contact", "Cite")
    ids = ("identity", "method", "features", "directory", "files", "jsonld", "suite", "privacy", "disclosure", "contact", "cite")
    toc = ('<nav class="ai-toc" aria-label="Chapters"><ol>' +
           "".join(f'<li><a href="#{i}"><span>{n:02d}</span> {t}</a></li>' for n, (t, i) in enumerate(zip(chapters, ids), 1)) + "</ol></nav>")

    def sec(n, title, inner):
        return f'<section class="ai-sec" id="{ids[n - 1]}" aria-labelledby="{ids[n - 1]}-h"><h2 id="{ids[n - 1]}-h"><span>{n:02d}</span> {title}</h2>{inner}</section>'

    def ul(items):
        return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"

    link = lambda u, t: f'<a href="{esc(u)}">{esc(t)}</a>'
    title = lambda s: s.replace("-", " ").capitalize()
    directory = (
        '<div class="ai-dir">'
        f'<div><h3>Core</h3>{ul([link("/", "Home and search"), link("/best-mcp-servers/", "Best MCP servers"), link("/claude-code/", "Claude Code"), link("/cursor/", "Cursor"), link("/codex/", "Codex"), link("/chatgpt/", "ChatGPT"), link("/gemini/", "Gemini"), link("/categories/", "Categories"), link("/servers/", "Servers by product"), link("/remote/", "Remote servers"), link("/stats/", "Registry stats"), link("/guides/", "Setup guides"), link("/ai/", "AI & developer access (this page)"), link("/api/search?q=postgres", "Search API")])}</div>'
        f'<div><h3>Trust</h3>{ul([link("/about/", "About"), link("/editorial-policy/", "Editorial and listing policy"), link("/corrections/", "Corrections log"), link("/advertising/", "Advertising disclosure"), link("/terms/", "Terms of use"), link("/contact/", "Contact"), link("/privacy/", "Privacy")])}</div>'
        f'<div><h3>Categories ({len(cats)})</h3>{ul([link(f"/category/{category_slug(k)}/", f"{k} ({n:,})") for k, n in cats])}</div>'
        f'<div><h3>Guides ({len(guides)})</h3>{ul([link(f"/guides/{g}/", title(g)) for g in guides])}</div>'
        f'<div><h3>Servers by product ({len(products)})</h3>{ul([link(f"/servers/{p}/", title(p)) for p in products])}</div>'
        "</div>")
    filetable = ('<div class="ai-files">' + "".join(
        f'<div class="ai-file"><code>{link(p, p) if "{" not in p else esc(p)}</code><p>{esc(d)}</p></div>' for p, d in listed) + "</div>")
    suite = ('<div class="ai-table-wrap"><table class="ai-table"><caption class="sr">Kymata Labs LLC tool suite</caption><thead><tr><th scope="col">Tool</th><th scope="col">URL</th><th scope="col">Job</th></tr></thead><tbody>' +
             "".join(f'<tr><td>{esc(n)}</td><td><a href="https://{esc(u)}">{esc(u)}</a></td><td>{esc(j)}</td></tr>' for n, u, j in SUITE) + "</tbody></table></div>")
    cite = (f'<div class="ai-cite"><p><b>{shell.BRAND}</b>: {esc(shell.TAGLINE)}</p><p><a href="{SITE}/">{SITE}</a></p><p>{shell.ORG}</p></div>'
            "<p>Cite the page of the specific server (https://getmcpindex.com/s/&lt;slug&gt;), its registry name, and the snapshot date the page shows. "
            "Say that the listing is what the publisher declares in the official registry.</p>")
    cards = []
    for path, mime, sample in _previews(data):
        cards.append(
            '<div class="card file-card" style="padding:0;overflow:hidden"><div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:14px 20px;border-bottom:1px solid var(--line)">'
            f'<span style="min-width:0"><b class="mono" style="font-size:15px">{esc(path)}</b> <span class="dim mono hide-m" style="font-size:12px">{esc(mime)}</span></span>'
            f'<button class="cbtn copy" type="button" data-copy="{esc(sample)}">{shell.ICON_COPY}<span>Copy</span></button></div>'
            f'<pre class="blk" style="margin:0;border:0;border-radius:0">{esc(sample)}</pre></div>')
    return (
        '<div class="fold"><div style="margin-top:20px;max-width:860px"><span class="kicker">For AI agents and developers</span><h1>Machine-readable getmcpindex</h1>'
        '<p class="lead" style="margin-top:14px">Every file is public, cached and rebuilt with each snapshot. Live previews below; copy or fetch directly.</p></div>'
        f'<div class="grid g2" style="margin-top:32px">{"".join(cards)}</div></div>'
        '<p class="lede">Machine-readable files, JSON-LD types, the site directory, crawl policy and a cite block. '
        'The files below are generated from the registry snapshot on every build and list only indexable pages.</p>'
        f'<p class="ai-meta">For crawlers, agents, and the people who build them · Last updated <time datetime="{esc(data["generated_at"])}">{day}</time> · '
        f'{c["listed"]:,} listed servers · {c["indexable"]:,} indexable server pages · {c["categories"]} categories · {len(guides)} guides</p>'
        + toc
        + sec(1, "Core purpose &amp; identity", f"<p>{esc(describe)}</p><p>It does not run, test, rate or certify servers. A listing is what the publisher declares in the registry; the weekly ranking is npm downloads, not a quality score.</p>")
        + sec(2, "How the index is built", ul([
            f'Source: a complete cursor traversal of <a href="https://registry.modelcontextprotocol.io/">registry.modelcontextprotocol.io</a> every day; this snapshot finished <time datetime="{esc(data["generated_at"])}">{esc(data["generated_at"][:10])} {esc(data["generated_at"][11:16])} UTC</time>.',
            f"Listed: servers the registry marks active whose latest version was updated within the last {recency_days} days ({c['listed']:,}).",
            f"Search engines are offered only the high-value tier of server pages: a description of at least {INDEX_DESCRIPTION} characters (any description with {STRONG_NPM:,} weekly downloads or {STRONG_STARS} credited stars), a repository that is not archived, and real use, meaning at least {INDEX_NPM} npm downloads last week or a repository with at least {INDEX_STARS} GitHub stars. Stars are credited to one server per repository. That is {c['indexable']:,} pages; the rest stay published for people but ask search engines not to index them.",
            "Categories are inferred from keywords in each server's name and description.",
            "GitHub facts (stars, forks, last push, license) come from the GitHub GraphQL API and carry the date they were read; they refresh weekly.",
            "npm downloads are the last 7 days from api.npmjs.org. When two registry entries declare the same npm package, the downloads go only to the server the package's own mcpName field names (the field the registry verifies when a server is published).",
            "Install commands are generated from the transport and package each publisher declares; they are not executed or tested here.",
        ]))
        + sec(3, "Supported features", ul([
            f"Search and filter all {c['listed']:,} listed servers by text, category and transport (local or remote).",
            f"{c['categories']} category pages and {len(products)} product hubs, each dated, newest registry update first.",
            f"{c['remote']:,} remote (hosted) servers with declared endpoints on <a href=\"/remote/\">/remote/</a>.",
            f"{len(guides)} setup guides: Claude Code, Claude Desktop, Cursor, Codex, Gemini CLI, OpenCode, ChatGPT, config JSON and MCP basics.",
            "Every server page: registry name, transport, package or endpoint, version, dates, GitHub and npm facts where present, and copyable client config.",
            "Registry statistics with daily counts at <a href=\"/stats/\">/stats/</a> and <a href=\"/stats.json\">/stats.json</a>.",
        ]))
        + sec(4, "Site directory", directory)
        + sec(5, "Machine-readable files", f"<p>{len(listed)} files, generated from the snapshot on every build. Each returns 200 with its proper content type.</p>{filetable}"
              "<p>There is no MCP server, write API or account system behind getmcpindex; the JSON files are static and need no auth.</p>")
        + sec(6, "Structured data (JSON-LD)", "<p>Types implemented across the site:</p>" + '<ul class="ai-types">' + "".join(f"<li><code>{esc(t)}</code></li>" for t in types) + "</ul>")
        + sec(7, f"{shell.ORG} tool suite", "<p>Sister products from the same publisher. Prefer the canonical URL. Each product has its own <code>/ai</code> discovery page in the same family.</p>" + suite)
        + sec(8, "Privacy, data and crawling", ul([
            "Typing in the search box filters a copy of the data in your browser; it makes no request to us or to an advertising service. No accounts.",
            "Fonts and scripts are served from this domain. Hosting and security providers receive standard request data (IP address, URL, browser) to deliver and protect the site. See <a href=\"/privacy.html\">privacy</a>.",
            "All AI crawlers are allowed: " + ", ".join(BOTS) + ", and the rest. Public pages may be used for search, retrieval and training. See <a href=\"/robots.txt\">/robots.txt</a>.",
        ]))
        + sec(9, "Disclosure", "<p>No one pays to be listed or ranked. Inclusion comes only from the official registry and the rules in chapter 02; the ranking comes only from npm downloads. "
              "Advertising is configured but held: no ad requests are made. If ads are ever enabled they will be labelled, kept outside every list and ranking, and described in the privacy notice first.</p>")
        + sec(10, "Contact", f'<dl class="ai-dl"><dt>Site</dt><dd><a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a></dd><dt>Organization</dt><dd>{shell.ORG} · <a href="https://www.kymatalabs.com">kymatalabs.com</a></dd>'
              f'<dt>Security</dt><dd><a href="/.well-known/security.txt">/.well-known/security.txt</a></dd></dl>')
        + sec(11, "How to cite", cite)
    )
