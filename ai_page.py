"""/ai/ (AI & developer access) and the machine-readable files it lists.

Everything here is generated from the snapshot on every build, so counts and dates
match the pages. A file is only listed on /ai/ if this module (or the build) writes it;
tests/test_ai_page.py checks that every listed path exists in the package.
"""
import datetime, html, json, pathlib, re

import ads, hubs, shell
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
        ("/llms-full.txt", "Every indexable server page on one line (the high-value tier the sitemap offers; other listed servers stay on the site but are not offered to search engines): title, page, registry name, description, transport, package, version and update date."),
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
        ("/rsl.json", "Content reuse notice: public pages may be used for search indexing, AI training and text and data mining, under the terms on reusing the data."),
        ("/.well-known/rsl.json", "The same reuse notice as /rsl.json at the well-known path."),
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
    tdmrep = json.dumps([{"location": "/", "tdm-reservation": 0}], indent=2) + "\n"
    (static / ".well-known/tdmrep.json").write_text(tdmrep)
    (static / "tdmrep.json").write_text(tdmrep)
    rsl = json.dumps({
        "@context": "https://schema.org", "@type": "CreativeWork", "name": "getmcpindex content reuse notice",
        "url": SITE + "/rsl.json", "license": SITE + "/terms/#reuse",
        "copyrightHolder": {"@type": "Organization", "name": shell.ORG, "url": "https://www.kymatalabs.com"},
        "ai": {"indexing": "allowed", "training": "allowed", "tdm": "allowed", "policy": SITE + "/ai/"},
        "description": "Public pages may be used for search indexing, AI training, search grounding and text and data mining. "
                       "Listings repeat what publishers declare in the official MCP registry; see the terms on reusing the data."}, indent=2) + "\n"
    (static / "rsl.json").write_text(rsl)
    (static / ".well-known/rsl.json").write_text(rsl)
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
        "ai_use": {"indexing": "allowed", "training": "allowed", "tdm": "allowed", "policy": SITE + "/rsl.json"},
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
    live = ads.enabled()
    status = ("Ads are live. They come from Google AdSense, appear only in boxes labelled Advertisement, and never change a listing or ranking."
              if live else
              "Ads are not live yet. The ad boxes are built into the pages but switched off, so no ad code loads and no ad request is made. "
              "When they start, they will come from Google AdSense and this page will say so.")
    lead = ('<div class="answer tp-lead"><div class="lbl"><span class="dot"></span>Summary</div>'
            '<p>No accounts and no tracking of our own. Your theme choice stays in your browser. '
            + ("Ads come from Google AdSense, which may use cookies; where the law requires, Google asks for your consent first.</p></div>" if live else
               "Ads are not live yet; when they start, Google AdSense may use cookies, and Google will ask for your consent where the law requires.</p></div>"))
    choices = "the <b>Advertising privacy choices</b> link in the footer of every page (it appears once Google's consent tool has loaded)"
    sections = (
        ("store", "What we store", '<p>One local-storage key, <span class="ic">theme</span>, set to dark or light. Clear it anytime from your browser. getmcpindex sets no cookies of its own.</p>'),
        ("logs", "Server logs", "<p>Our host keeps standard request logs (IP, URL, time) for security, for a limited period.</p>"),
        ("adsense", "Ads (Google AdSense)",
         f"<p>{status}</p>"
         "<p>Google AdSense is run by Google LLC. To show an ad, Google receives your IP address, browser details and the page address, and it may read or set cookies "
         "or similar identifiers to serve and measure ads, limit repeats and stop fraud. We ask Google for non-personalised ads, and search text you type is never "
         "part of an ad request: pages with a search query in the address do not request ads.</p>"
         '<p>How Google uses this information: <a href="https://policies.google.com/technologies/ads" rel="noopener">Google advertising technologies</a> and '
         '<a href="https://policies.google.com/technologies/partner-sites" rel="noopener">how Google uses information from sites that use its services</a>. '
         'See also the <a href="/advertising/">advertising disclosure</a>.</p>'),
        ("cookies", "Cookies",
         "<p>getmcpindex sets no cookies of its own. When ads run, Google and its ad partners may set or read cookies in your browser for the purposes above. "
         "You can block or delete cookies in your browser settings, and turn off ad personalisation at "
         '<a href="https://myadcenter.google.com/" rel="noopener">My Ad Center</a>. The site works the same either way.</p>'),
        ("consent", "Consent and your choices",
         "<p>In the European Economic Area, the UK and Switzerland, and in US states with their own privacy laws, Google's consent message asks for your choice "
         f"before ads use cookies in ways that need consent. You can change or withdraw that choice at any time with {choices}.</p>"),
        ("contact", "Contact", f'<p>Questions about privacy: <a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a>, or see the <a href="/contact/">contact page</a>.</p>'),
    )
    body = hubs.trust_layout("Legal", "Privacy", "Short version: no accounts, no tracking of our own, and ads only with Google's consent tools.",
                             'By the Kymata Labs editorial team · Updated <time datetime="2026-12-16">Dec 16, 2026</time>', sections, lead=lead)
    return hubs.page(
        "Privacy" + shell.SUFFIX,
        "How getmcpindex handles request logs, the theme saved on your device, and Google AdSense ads, cookies and consent choices.",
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
    link = lambda u, t: f'<a href="{esc(u)}">{esc(t)}</a>'
    words = {"mcp": "MCP", "chatgpt": "ChatGPT", "json": "JSON", "cli": "CLI", "opencode": "OpenCode", "claude": "Claude", "cursor": "Cursor",
             "codex": "Codex", "gemini": "Gemini", "vs": "vs", "api": "API", "sql": "SQL", "github": "GitHub", "ai": "AI"}
    def title(s):
        text = " ".join(words.get(w, w) for w in s.split("-"))
        text = text.replace("Claude code", "Claude Code").replace("Claude desktop", "Claude Desktop")
        return text[:1].upper() + text[1:]

    def defs(items, cls=""):
        """Definition cards: a small caps term over its explanation."""
        return f'<dl class="ai-defs ai-wide{cls}">' + "".join(f'<div class="ai-def"><dt>{k}</dt><dd>{v}</dd></div>' for k, v in items) + "</dl>"

    def feats(items):
        """Feature cards: a bold name, a figure or tag, one sentence."""
        return '<div class="ai-feats ai-wide">' + "".join(
            f'<div class="ai-feat"><span class="k">{k}</span><b>{n}</b><p>{d}</p></div>' for k, n, d in items) + "</div>"

    def chips(items):
        return '<div class="ai-chips">' + "".join(f'<a class="chip" href="{esc(u)}">{esc(t)}</a>' for u, t in items) + "</div>"

    core = [("/", "Home and search"), ("/best-mcp-servers/", "Best MCP servers"), ("/claude-code/", "Claude Code"), ("/cursor/", "Cursor"), ("/codex/", "Codex"),
            ("/chatgpt/", "ChatGPT"), ("/gemini/", "Gemini"), ("/categories/", "Categories"), ("/servers/", "Servers by product"), ("/remote/", "Remote servers"),
            ("/stats/", "Registry stats"), ("/guides/", "Setup guides"), ("/ai/", "AI & developer access (this page)"), ("/api/search?q=postgres", "Search API")]
    trust = [("/about/", "About"), ("/editorial-policy/", "Editorial and listing policy"), ("/corrections/", "Corrections log"), ("/advertising/", "Advertising disclosure"),
             ("/terms/", "Terms of use"), ("/contact/", "Contact"), ("/privacy/", "Privacy")]
    links = lambda items: '<div class="tp-links ai-wide">' + "".join(link(u, t) for u, t in items) + "</div>"
    group = lambda h, inner: f'<div class="ai-group"><h3>{h}</h3>{inner}</div>'
    directory = (group("Core", links(core)) + group("Trust", links(trust))
                 + group(f"Categories ({len(cats)})", chips([(f"/category/{category_slug(k)}/", f"{k} ({n:,})") for k, n in cats]))
                 + group(f"Guides ({len(guides)})", chips([(f"/guides/{g}/", title(g)) for g in guides]))
                 + group(f"Servers by product ({len(products)})", chips([(f"/servers/{p}/", title(p)) for p in products])))
    filetable = ('<div class="ai-files ai-wide">' + "".join(
        f'<div class="ai-file"><code>{link(p, p) if "{" not in p else esc(p)}</code><p>{esc(d)}</p></div>' for p, d in listed) + "</div>")
    previews = ('<div class="ai-previews ai-wide">' + "".join(
        f'<div class="ai-prev"><div class="ai-prev-h"><span><b class="mono">{esc(path)}</b> <span class="dim mono hide-m">{esc(mime)}</span></span>'
        f'<button class="cbtn copy" type="button" data-copy="{esc(sample)}" aria-label="Copy {esc(path)}">{shell.ICON_COPY}<span>Copy</span></button></div>'
        f'<pre class="blk">{esc(sample)}</pre></div>' for path, mime, sample in _previews(data)) + "</div>")
    suite = ('<div class="ai-table-wrap"><table class="ai-table"><caption class="sr">Kymata Labs LLC tool suite</caption><thead><tr><th scope="col">Tool</th><th scope="col">URL</th><th scope="col">Job</th></tr></thead><tbody>' +
             "".join(f'<tr><td>{esc(n)}</td><td><a href="https://{esc(u)}">{esc(u)}</a></td><td>{esc(j)}</td></tr>' for n, u, j in SUITE) + "</tbody></table></div>")
    cite = (f'<div class="ai-cite"><p><b>{shell.BRAND}</b>: {esc(shell.TAGLINE)}</p><p><a href="{SITE}/">{SITE}</a></p><p>{shell.ORG}</p></div>'
            "<p>Cite the page of the specific server (https://getmcpindex.com/s/&lt;slug&gt;), its registry name, and the snapshot date the page shows. "
            "Say that the listing is what the publisher declares in the official registry.</p>")
    gen = data["generated_at"]
    sections = [
        ("identity", "Core purpose & identity",
         f"<p>{esc(describe)}</p><p>It does not run, test, rate or certify servers. A listing is what the publisher declares in the registry; the weekly ranking is npm downloads, not a quality score.</p>"),
        ("method", "How the index is built", defs([
            ("Source", f'A complete cursor traversal of <a href="https://registry.modelcontextprotocol.io/">registry.modelcontextprotocol.io</a> every day; this snapshot finished <time datetime="{esc(gen)}">{esc(gen[:10])} {esc(gen[11:16])} UTC</time>.'),
            ("Listed", f"Servers the registry marks active whose latest version was updated within the last {recency_days} days ({c['listed']:,})."),
            ("Search tier", f"Search engines are offered only the high-value tier of server pages: a description of at least {INDEX_DESCRIPTION} characters (any description with {STRONG_NPM:,} weekly downloads or {STRONG_STARS} credited stars), a repository that is not archived, and real use, meaning at least {INDEX_NPM} npm downloads last week."),
            ("Categories", "Inferred from keywords in each server's name and description."),
            ("GitHub facts", "Stars, forks, last push and license come from the GitHub GraphQL API and carry the date they were read; they refresh weekly."),
            ("npm downloads", "The last 7 days from api.npmjs.org. When two registry entries declare the same npm package, the downloads go only to the server the package's own mcpName field names (the field the registry verifies when a server is published)."),
            ("Install commands", "Generated from the transport and package each publisher declares; they are not executed or tested here."),
        ])),
        ("features", "Supported features", feats([
            ("Search", f"{c['listed']:,} servers", f"Search and filter every listed server by text, category and transport (local or remote)."),
            ("Browse", f"{c['categories']} categories", f"Category pages and {len(products)} product hubs, each dated, newest registry update first."),
            ("Remote", f"{c['remote']:,} hosted servers", 'Declared endpoints for hosted servers on <a href="/remote/">/remote/</a>.'),
            ("Guides", f"{len(guides)} setup guides", "Claude Code, Claude Desktop, Cursor, Codex, Gemini CLI, OpenCode, ChatGPT, config JSON and MCP basics."),
            ("Server pages", "One per server", "Registry name, transport, package or endpoint, version, dates, GitHub and npm facts where present, and copyable client config."),
            ("Statistics", "Daily counts", 'Registry statistics at <a href="/stats/">/stats/</a> and <a href="/stats.json">/stats.json</a>.'),
        ])),
        ("directory", "Site directory", directory),
        ("files", "Machine-readable files",
         f"<p>{len(listed)} files, generated from the snapshot on every build. Each returns 200 with its proper content type. Preview four of them here and copy the contents, or fetch any file directly.</p>"
         + previews + filetable
         + "<p>There is no MCP server, write API or account system behind getmcpindex; the JSON files are static and need no auth.</p>"),
        ("jsonld", "Structured data (JSON-LD)", "<p>Types implemented across the site:</p>" + '<ul class="ai-types ai-wide">' + "".join(f"<li><code>{esc(t)}</code></li>" for t in types) + "</ul>"),
        ("suite", f"{shell.ORG} tool suite", "<p>Sister products from the same publisher. Prefer the canonical URL. Each product has its own <code>/ai</code> discovery page in the same family.</p>" + suite),
        ("privacy", "Privacy, data and crawling", defs([
            ("Search", "Typing in the search box filters a copy of the data in your browser; it makes no request to us or to an advertising service. No accounts."),
            ("Hosting", 'Fonts and scripts are served from this domain. Hosting and security providers receive standard request data (IP address, URL, browser) to deliver and protect the site. See <a href="/privacy/">privacy</a>.'),
        ]) + '<div class="ai-group"><h3>Crawlers: all allowed</h3><p>Public pages may be used for search, retrieval and training. See <a href="/robots.txt">/robots.txt</a>.</p>'
            '<ul class="ai-types ai-wide">' + "".join(f"<li><code>{esc(b)}</code></li>" for b in BOTS) + "</ul><p>And the rest.</p></div>"),
        ("disclosure", "Disclosure",
         "<p>No one pays to be listed or ranked. Inclusion comes only from the official registry and the rules in chapter 02; the ranking comes only from npm downloads. "
         + ("Ads come from Google AdSense, in boxes labelled Advertisement that never change a listing or ranking. See <a href=\"/privacy/\">privacy</a>.</p>" if ads.enabled() else "Ads are not live yet: the ad boxes are switched off and no ad request is made. When they start they will come from Google AdSense, labelled, and never change a listing or ranking.</p>")),
        ("contact", "Contact", defs([
            ("Site", f'<a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a>'),
            ("Organization", f'{shell.ORG} · <a href="https://www.kymatalabs.com">kymatalabs.com</a>'),
            ("Security", '<a href="/.well-known/security.txt">/.well-known/security.txt</a>'),
        ], " c3")),
        ("cite", "How to cite", cite),
    ]
    tile = lambda v, k: f'<div class="card stat"><div class="v">{esc(str(v))}</div><div class="k">{esc(k)}</div></div>'
    glance = ('<div class="grid g4 m2 tp-glance">' + tile(f"{c['listed']:,}", "Listed servers") + tile(f"{c['indexable']:,}", "Indexable server pages")
              + tile(c["categories"], "Categories") + tile(len(listed), "Machine-readable files") + "</div>")
    byline = f'For crawlers, agents, and the people who build them · Last updated <time datetime="{esc(gen)}">{day}</time>'
    return hubs.trust_layout(
        "For AI agents and developers", "Machine-readable getmcpindex",
        "Machine-readable files, JSON-LD types, the site directory, crawl policy and a cite block. Every file is public, cached and rebuilt with each snapshot, and lists only indexable pages.",
        byline, sections, glance=glance)
