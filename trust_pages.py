"""Trust pages: who publishes the index, how listings and rankings work, terms, advertising, corrections.

Every statement here describes how this codebase actually behaves; when the behavior changes, the page
changes in the same pull request. CORRECTIONS lists only real, dated fixes to published data.
"""
import html

import build_data, hubs, server_value, shell

SITE = hubs.SITE
TEAM = "Kymata Labs editorial team"
ORG_URL = "https://www.kymatalabs.com"
UPDATED = "2026-12-02"

# (date, what was wrong, what changed). Data corrections only; design and markup fixes are not listed.
CORRECTIONS = (
    ("2026-12-02", "npm weekly downloads for a package that several registry entries declare were credited to every one of them.",
     "Downloads are now credited only to the server named in the package's own mcpName field; other entries show no download count."),
    ("2026-12-02", "The home page ranking could show one npm package twice when two registry entries declared it.",
     "The ranking now counts each npm package once."),
    ("2026-12-01", "Category inference filed some servers under the wrong category.",
     "Inference was rebuilt and category pages were regenerated from the corrected labels."),
)

PAGES = {}


def _page(slug, title, desc, h1, lede, sections, ld_type):
    url = f"{SITE}/{slug}/"
    body = (f"<h1>{html.escape(h1)}</h1>"
            f'<p class="lede">{lede}</p>'
            f'<p class="byline">By the {TEAM} · Updated <time datetime="{UPDATED}">{UPDATED}</time></p>'
            + "".join(f'<section class="d-card" id="{sid}"><h2 class="d-h">{html.escape(t)}</h2>{inner}</section>'
                      for sid, t, inner in sections))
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


def build(data, recency_days, indexable_days, min_description):
    mail = f'<a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a>'
    reg = '<a href="https://registry.modelcontextprotocol.io/">official MCP registry</a>'
    day = data["generated_date"]
    out = []
    out.append(("about", *_page(
        "about", "About getmcpindex",
        f"Who publishes getmcpindex, what it covers and how it is built: a daily reading of the official MCP registry by {shell.ORG}.",
        "About getmcpindex",
        f"getmcpindex is a directory of Model Context Protocol (MCP) servers, published by {shell.ORG}. It reads every record "
        f"in the {reg} each day and turns it into a searchable page with install steps for common AI apps.",
        (("what", "What it is", _p(
            "The index covers what server publishers declare in the official registry: names, descriptions, transports, "
            "packages, remote endpoints and versions. It adds public signals where they exist: GitHub stars, forks, last commit "
            "and license, and npm weekly downloads. Each figure carries the date it was read.",
            f"The current snapshot is dated <time datetime=\"{day}\">{day}</time>.")),
         ("who", "Who runs it", _p(
             f"getmcpindex is run by the {TEAM} at {shell.ORG}, the publisher of "
             + _and([f'<a href="{u}">{html.escape(n)}</a>' for n, u, _ in shell.FAMILY]) + ".",
             f"The team writes the guides, sets the listing and ranking rules on the <a href=\"/editorial-policy/\">editorial policy</a> page "
             f"and answers corrections at {mail}.")),
         ("not", "What it is not", _p(
             "getmcpindex does not run, test, audit or certify servers. A listing records what a publisher declared; it is not a "
             "safety review or an endorsement. Read a server's source and permissions before you connect it to an AI app.")),
         ("data", "Data and machine access", _p(
             'The same data is available as <a href="/llms.txt">llms.txt</a>, <a href="/llms-full.txt">llms-full.txt</a>, '
             '<a href="/feed.json">a JSON feed</a> and <a href="/stats.json">registry statistics</a>. The '
             '<a href="/ai/">AI &amp; developer access</a> page lists every machine-readable file.'))),
        "AboutPage")))
    out.append(("contact", *_page(
        "contact", "Contact getmcpindex",
        f"How to reach the {TEAM}: corrections, listing questions, takedown requests, privacy and security reports for getmcpindex.",
        "Contact",
        f"Email {mail}. One inbox handles every request below; put the topic in the subject line.",
        (("topics", "What to send", _ul(
            "<strong>Corrections</strong>: the page URL, what is wrong, and a source that shows the right value.",
            "<strong>Listing questions</strong>: listings come from the official registry. To change a name, description or package, "
            "update the record in the registry; the next daily read picks it up.",
            "<strong>Removal or takedown</strong>: the page URL and the reason. See <a href=\"/terms/#takedown\">takedown requests</a>.",
            "<strong>Privacy</strong>: see the <a href=\"/privacy.html\">privacy notice</a> for what to include.",
            '<strong>Security</strong>: the contact in <a href="/.well-known/security.txt">security.txt</a>.')),
         ("reply", "What happens next", _p(
             "The editorial team reads every message. Confirmed data errors are fixed in the build and listed on the "
             "<a href=\"/corrections/\">corrections log</a>.")),
         ("org", "Publisher", _p(f"{shell.ORG} · <a href=\"{ORG_URL}\">kymatalabs.com</a> · {mail}"))),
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
            "No ads are served. The advertising integration is configured but held, and no ad requests are made. This page will say "
            "when that changes.")),
         ("rules", "Rules if ads run", _ul(
             "Ads come only from Google AdSense, and every ad is labeled as advertising.",
             "No ad appears inside a list, ranking, search result or install instruction.",
             "No sponsored listings, paid placements or paid reviews. Inclusion and ranking follow the <a href=\"/editorial-policy/\">editorial policy</a> only.",
             "Consent and privacy choices are handled as described in the <a href=\"/privacy.html\">privacy notice</a>.")),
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
