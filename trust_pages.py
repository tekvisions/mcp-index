"""Trust pages: who publishes the index, how listings and rankings work, terms, advertising, corrections.

Every statement here describes how this codebase actually behaves; when the behavior changes, the page
changes in the same pull request. CORRECTIONS lists only real, dated fixes to published data.
"""
import html

import ads, build_data, hubs, server_value, shell

SITE = hubs.SITE
TEAM = "Kymata Labs editorial team"
ORG_URL = "https://www.kymatalabs.com"
UPDATED = "2026-12-30"

# (date, what was wrong, what changed). Data corrections only; design and markup fixes are not listed.
CORRECTIONS = (
    ("2026-12-30", "The Figranium listing was published under the previous product name Figranium MCP.",
     "Renamed Figranium MCP to Figranium Browsers MCP at the publisher's request."),
    ("2026-12-17", "Server pages for GitHub-namespaced entries with no repository in their registry record linked a GitHub URL built from the registry name, which often did not exist (reported for DarkGen Studio).",
     "A page now links a repository only when the registry record declares one or the publisher has confirmed it to us. Pages without one show no repository link."),
    ("2026-12-07", "Hosted (remote) servers that declare no header or variable were labelled \"No auth\", including servers whose own description says OAuth or API-key access (reported for Graviola).",
     "The Auth field now reads the declared variables and headers, then the publisher's own description. A hosted server that declares nothing shows \"Not declared\" instead of \"No auth\"; \"No auth\" stays only for local servers that declare no credential."),
    ("2026-12-02", "npm weekly downloads for a package that several registry entries declare were credited to every one of them.",
     "Downloads are now credited only to the server named in the package's own mcpName field; other entries show no download count."),
    ("2026-12-02", "The home page ranking could show one npm package twice when two registry entries declared it.",
     "The ranking now counts each npm package once."),
    ("2026-12-01", "Category inference filed some servers under the wrong category.",
     "Inference was rebuilt and category pages were regenerated from the corrected labels."),
)

PAGES = {}
KICKERS = {"contact": "Get in touch", "terms": "Legal", "advertising": "How we work", "corrections": "Accountability",
           "editorial-policy": "How we work"}


def _byline():
    return f'By the {TEAM} · Updated <time datetime="{UPDATED}">{shell.human_day(UPDATED)}</time>'


def _page(slug, title, desc, h1, lede, sections, ld_type):
    url = f"{SITE}/{slug}/"
    lead = ""
    if slug == "contact":
        lead = (f'<section class="d-card tp-mail"><span class="kicker">Email</span>'
                f'<a class="tp-mail-a" href="mailto:{shell.CONTACT}">{shell.CONTACT}</a>'
                '<p>One inbox for corrections, listing questions, takedowns, privacy and security. Put the topic in the subject line.</p></section>')
    body = hubs.trust_layout(KICKERS.get(slug, "How we work"), h1, lede, _byline(), sections, lead=lead)
    org = {"@type": "Organization", "name": shell.ORG, "url": ORG_URL, "email": shell.CONTACT}
    ld = {"@context": "https://schema.org", "@type": ld_type, "name": h1, "url": url, "dateModified": UPDATED,
          "author": {"@type": "Organization", "name": TEAM, "parentOrganization": org},
          "publisher": org, "isPartOf": {"@type": "WebSite", "name": shell.BRAND, "url": SITE + "/"}}
    return url, hubs.page(title + shell.SUFFIX, desc, url, [("Home", SITE + "/"), (h1, url)], body, extra_ld=[ld])


def _p(*xs):
    return "".join(f"<p>{x}</p>" for x in xs)


def _and(xs):
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def _ul(*xs):
    return "<ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul>"


def _concept_about(data):
    shell.bind(data)
    records, listed = data.get("registry_records"), data.get("server_count")
    if not isinstance(listed, int):
        rows = data.get("servers")
        listed = len(rows) if isinstance(rows, list) else None

    def tile(v, k):
        return f'<div class="card stat"><div class="v">{html.escape(str(v))}</div><div class="k">{html.escape(k)}</div></div>'

    rec = f"{records:,}" if isinstance(records, int) else "—"
    live = f"{listed:,}" if isinstance(listed, int) else "—"
    glance = f'<div class="grid g3 tp-glance">{tile(rec, "Records read per snapshot")}{tile(live, "Listed (active, 30 days)")}{tile("Daily", "Refresh target")}</div>'
    sections = (
        ("what", "What we do", "<p>Search, sort and explain. Install counts come from npm's public downloads API; stars and commits from GitHub.</p>"),
        ("not", "What we don't do", '<p>We don\'t run, audit or certify servers. "Official" means the server is published under the vendor\'s own registry namespace, nothing more.</p>'),
        ("who", "Who runs it", f"<p>getmcpindex is built by {html.escape(shell.ORG)}. No paid placements. Ads, if any, will be labelled.</p>"),
        ("more", "Policies and contact", '<ul><li><a href="/editorial-policy/">Editorial and listing policy</a></li><li><a href="/corrections/">Corrections log</a></li>'
                 f'<li><a href="/contact/">Contact</a> · <a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a></li></ul>'),
    )
    body = hubs.trust_layout("About", "A plain index of the official MCP registry",
                             "getmcpindex reads every record in the official Model Context Protocol registry, keeps the ones updated in the last 30 days, and adds a one-line install for each AI app.",
                             _byline(), sections, glance=glance)
    url = f"{SITE}/about/"
    desc = f"Who publishes getmcpindex, what it covers and how it is built: a daily reading of the official MCP registry by {shell.ORG}."
    org = {"@type": "Organization", "name": shell.ORG, "url": ORG_URL, "email": shell.CONTACT}
    ld = {"@context": "https://schema.org", "@type": "AboutPage", "name": "A plain index of the official MCP registry", "url": url,
          "dateModified": UPDATED, "author": {"@type": "Organization", "name": TEAM, "parentOrganization": org}, "publisher": org}
    return url, hubs.page("About" + shell.SUFFIX, desc, url, [("Home", SITE + "/"), ("About", url)], body, extra_ld=[ld])


def build(data, recency_days, indexable_days, min_description):
    mail = f'<a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a>'
    reg = '<a href="https://registry.modelcontextprotocol.io/">official MCP registry</a>'
    day = data["generated_date"]
    out = []
    out.append(("about", *_concept_about(data)))
    out.append(("contact", *_page(
        "contact", "Contact",
        f"How to reach the {TEAM}: corrections, listing questions, takedown requests, privacy and security reports for getmcpindex.",
        "Contact",
        f"Email {mail}. One inbox handles every request below; put the topic in the subject line.",
        (("topics", "What to send", _ul(
            "<strong>Corrections</strong>: the page URL, what is wrong, and a source that shows the right value.",
            "<strong>Listing questions</strong>: listings come from the official registry. To change a name, description or package, "
            "update the record in the registry; the next daily read picks it up.",
            "<strong>Removal or takedown</strong>: the page URL and the reason. See <a href=\"/terms/#takedown\">takedown requests</a>.",
            "<strong>Privacy</strong>: see the <a href=\"/privacy/\">privacy notice</a> for what to include.",
            '<strong>Security</strong>: the contact in <a href="/.well-known/security.txt">security.txt</a>.')),
         ("reply", "What happens next", _p(
             "The editorial team reads every message. Confirmed data errors are fixed in the build and listed on the "
             "<a href=\"/corrections/\">corrections log</a>.")),
         ("org", "Publisher", _p(f"{shell.ORG} · <a href=\"{ORG_URL}\">kymatalabs.com</a> · {mail}")),
         ("policies", "Site and legal pages", '<div class="tp-links"><a href="/about/">About</a><a href="/editorial-policy/">Editorial policy</a>'
          '<a href="/corrections/">Corrections</a><a href="/advertising/">Advertising</a><a href="/terms/">Terms of use</a><a href="/privacy/">Privacy</a></div>')),
        "ContactPage")))
    out.append(("editorial-policy", *_page(
        "editorial-policy", "Editorial and Listing Policy",
        "How getmcpindex decides which MCP servers are listed, indexed and ranked, where every fact comes from and how errors are corrected.",
        "Editorial and listing policy",
        "These are the rules the build applies to every server. They are the same for every publisher, and no one can pay to change them.",
        (("inclusion", "Which servers are listed", _p(
            f"Every record in the {reg} is read every day. Search and the catalog list servers the registry marks active and that "
            f"were updated in the last {recency_days} days.",
            f"An active server updated in the last {indexable_days} days also gets its own page when it links a source repository, "
            f"declares a package or a remote endpoint, and has a description of at least {min_description} characters.")),
         ("indexing", "Which pages search engines index", _p(
             "Search engines are offered only server pages that show real use: at least "
             f"{build_data.INDEX_NPM} npm downloads in the latest week, or a source repository with at least "
             f"{build_data.INDEX_STARS} GitHub stars. Stars belong to a repository, so when several servers share one, only the "
             "server with the most downloads is credited. The page also needs a description of at least "
             f"{build_data.INDEX_DESCRIPTION} characters (any description is enough when the server has {build_data.STRONG_NPM:,} weekly downloads "
             f"or {build_data.STRONG_STARS} credited stars) and a repository that is not archived. Every other server page stays "
             "published and linked for people, but asks search engines not to index it.")),
         ("sources", "Where facts come from", _ul(
             "Names, descriptions, versions, transports, packages and endpoints: the publisher's registry record, unedited.",
             "Stars, forks, last commit and license: the GitHub API, with the date read.",
             "Weekly downloads: the npm downloads API. A package that several entries declare is credited only to the server named in the package's mcpName.",
             "Categories: inferred from the registry name and description by keyword rules applied in the build.",
             "Setup steps: written by the editorial team from each AI app's own documentation.")),
         ("signals", "Maintenance signals on server pages", _ul(
             "Registry entry updated: the date the publisher last updated the registry record. Marked as a concern after 120 days.",
             "Last commit pushed: from the GitHub API, with the date it was read. Marked as a concern after 180 days without a push. An archived repository is always marked.",
             "License: the license GitHub detects in the repository, or none.",
             "Declared way to run: whether the registry entry declares a package (npm, PyPI, OCI and others) or a hosted endpoint.",
             f"npm downloads over 12 weeks: the mean of the last four weeks against the first four. A change of {server_value.TREND_PCT}% or more is rising or falling; "
             "anything smaller is steady; no downloads in the first four weeks is new.",
             "These are published facts. getmcpindex does not run, test or audit servers, so the signals say nothing about whether a server works or is safe.")),
         ("ranking", "How rankings work", _p(
             "The home page ranking orders listed servers by npm downloads in the most recent week. Each npm package appears once. "
             "Servers without an npm package are not in that ranking. Nothing else changes the order.")),
         ("independence", "Independence", _p(
             "Listings, rankings and categories are never sold. Advertising, if it runs, never influences them; see the "
             "<a href=\"/advertising/\">advertising disclosure</a>.")),
         ("corrections", "Corrections", _p(
             f"Report errors to {mail}. Confirmed data errors are fixed in the build and recorded, with dates, on the "
             "<a href=\"/corrections/\">corrections log</a>."))),
        "WebPage")))
    out.append(("terms", *_page(
        "terms", "Terms of Use",
        f"Terms for using getmcpindex: what the listings mean, how the data may be reused, trademarks, liability, and how to request a takedown.",
        "Terms of use",
        f"getmcpindex.com is operated by {shell.ORG}. By using the site you agree to these terms.",
        (("listings", "Listings are declarations", _p(
            "Server details are what publishers declared in the official MCP registry. getmcpindex does not run, test or certify any "
            "server and makes no promise that a server is safe, available, accurate or fit for a purpose. You are responsible for "
            "what you install and connect to your AI apps.")),
         ("reuse", "Reusing the data", _p(
             "You may read, link to, quote and process the index, including with automated tools and AI systems, under the "
             "<a href=\"/robots.txt\">crawl policy</a>. Cite the server page URL and the snapshot date. Publisher descriptions remain "
             "their authors' text.")),
         ("marks", "Names and trademarks", _p(
             "Product and company names belong to their owners. Their appearance in a listing does not mean the owner endorses or is "
             "affiliated with getmcpindex.")),
         ("takedown", "Takedown requests", _p(
             f"If a page infringes your rights or exposes personal data, email {mail} with the page URL, the content concerned and "
             "your reason. Content that comes from the registry is best fixed at the source, which also removes it here on the next "
             "daily read.")),
         ("liability", "No warranty", _p(
             f"The site is provided as is. To the extent the law allows, {shell.ORG} is not liable for losses arising from use of the "
             "site or of any listed server.")),
         ("changes", "Changes", _p("Material changes to these terms are dated on this page."))),
        "WebPage")))
    out.append(("advertising", *_page(
        "advertising", "Advertising Disclosure",
        "How getmcpindex handles advertising: current status, how any ads would be labeled, and why ads never affect listings or rankings.",
        "Advertising disclosure",
        "getmcpindex is free to use. It may be supported by advertising; this page says how.",
        (("status", "Current status", _p(
            "Ads are live, served by Google AdSense." if ads.enabled() else
            "Ads are not live yet. The ad boxes are built into the pages but switched off, so no ad code loads and no ad request is made. "
            "This page will say when that changes.")),
         ("rules", "Rules if ads run", _ul(
             "Ads come only from Google AdSense, and every ad is labelled Advertisement.",
             "Ads sit in their own labelled boxes: below the home page search, after the facts on a server page, between rows of long newest-first lists, and at the end of a page. Never inside a ranking, a search result or an install instruction, and never next to an install or copy button.",
             "No sponsored listings, paid placements or paid reviews. Inclusion and ranking follow the <a href=\"/editorial-policy/\">editorial policy</a> only.",
             "Consent and privacy choices are handled as described in the <a href=\"/privacy/\">privacy notice</a>.")),
         ("affiliate", "Affiliate links", _p("getmcpindex uses no affiliate links."))),
        "WebPage")))
    rows = "".join(f'<tr><td><time datetime="{d}">{d}</time></td><td>{html.escape(w)}</td><td>{html.escape(f)}</td></tr>'
                   for d, w, f in CORRECTIONS)
    out.append(("corrections", *_page(
        "corrections", "Corrections Log",
        "Dated corrections to MCP server data published on getmcpindex: what was wrong, what changed, and how to report an error you find.",
        "Corrections log",
        f"Every confirmed error in published data is listed here with the date it was fixed. Report one to {mail}.",
        (("log", "Corrections", '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th scope="col">Fixed</th>'
                                '<th scope="col">What was wrong</th><th scope="col">What changed</th></tr></thead>'
                                f"<tbody>{rows}</tbody></table></div>"),
         ("scope", "What is listed", _p(
             "Corrections to data the index publishes: counts, attributions, categories and facts. A publisher changing its own "
             "registry record is an update, not a correction, and is not listed."))),
        "WebPage")))
    return out


def write(static, data, recency_days, indexable_days, min_description):
    urls = []
    for slug, url, text in build(data, recency_days, indexable_days, min_description):
        (static / slug).mkdir(exist_ok=True)
        (static / slug / "index.html").write_text(text)
        urls.append((url, UPDATED))
    return urls
