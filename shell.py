"""Shared site chrome for every page type (Contour Signal design).

One head, header and footer so the brand, fonts, theme and scripts stay identical
across the home page, server pages, hubs and guides. The visible wordmark is
"get/mcp/index"; in text, titles and metadata the brand is the single string
BRAND so it matches the domain.
"""
import html

import ads

BRAND = "getmcpindex"
SUFFIX = " | " + BRAND
THEME_DARK = "#0D0C0B"
THEME_LIGHT = "#FAFAF8"

NAV = (("Servers", "/"), ("Best", "/best-mcp-servers/"), ("Top 100", "/top-mcp-servers/"), ("Categories", "/categories/"), ("Guides", "/guides/"), ("Stats", "/stats/"))
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
SEARCH_COUNT = None
SNAPSHOT = None
ICON_SHIELD = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
               'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>'
               '<path d="m9 12 2 2 4-4"/></svg>')
ICON_LOCK = ('<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
             'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/>'
             '<path d="M8 11V7a4 4 0 0 1 7.5-2"/></svg>')
def code_words(code):
    """Escaped command text. A one-line shell command gets one nowrap span per word so a phone wraps between words,
    never inside a flag (browsers may break after the hyphens of --transport); configs and UI paths stay as written."""
    code = str(code)
    if "\n" in code or code[:1] in "{[" or "\u2192" in code:
        return html.escape(code)
    out = []
    for part in code.split(" "):
        cls = "w br" if part.startswith("http://") or part.startswith("https://") or "/" in part or len(part) > 14 else "w"
        out.append(f'<span class="{cls}">{html.escape(part)}</span>')
    return " ".join(out)


ICON_COPY = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
             'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/>'
             '<path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>')
ICON_EXT = ('<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7M8 7h9v9"/></svg>')


def _parts(iso):
    text = str(iso or "")
    if len(text) < 10 or text[4] != "-" or text[7] != "-":
        return None
    try:
        month = _MONTHS[int(text[5:7]) - 1]
        day, year = int(text[8:10]), int(text[0:4])
    except (ValueError, IndexError):
        return None
    hh = mm = None
    if len(text) >= 16 and text[10] in "T " and text[11:13].isdigit() and text[14:16].isdigit():
        hh, mm = int(text[11:13]), text[14:16]
    return month, day, year, hh, mm


def human_short(iso):
    """Month and day, as the mocks print a last-commit tile: Dec 1."""
    p = _parts(iso)
    if not p:
        return human_day(iso)
    month, day, _year, _hh, _mm = p
    return f"{month} {day}"


def human_day(iso):
    p = _parts(iso)
    if not p:
        return str(iso or "")[:10]
    month, day, year, _hh, _mm = p
    return f"{month} {day}, {year}"


def human_at(iso):
    p = _parts(iso)
    if not p:
        return human_day(iso)
    month, day, year, hh, mm = p
    if hh is None:
        return f"{month} {day}, {year}"
    return f"{month} {day} at {hh}:{mm} UTC"


def snapshot_label(iso):
    p = _parts(iso)
    if not p:
        return ""
    month, day, year, hh, mm = p
    if hh is None:
        return f"Snapshot {month} {day}, {year}"
    return f"Snapshot {month} {day}, {year} · {hh}:{mm} UTC"


def bind(data):
    """Remember the snapshot's listed count and capture time for the shared chrome."""
    global SEARCH_COUNT, SNAPSHOT
    if not isinstance(data, dict):
        return
    n = data.get("server_count")
    if not isinstance(n, int):
        rows = data.get("servers")
        n = len(rows) if isinstance(rows, list) else None
    SEARCH_COUNT = n
    SNAPSHOT = data.get("generated_at") or data.get("generated_date")


def search_phrase():
    if isinstance(SEARCH_COUNT, int):
        return f"Search {SEARCH_COUNT:,} servers"
    return "Search servers"


def copy_button(label="Copy", attrs=""):
    return f'<button class="copy" type="button" {attrs}>{ICON_COPY}<span>{html.escape(label)}</span></button>'
_SEARCH = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/>'
           '<path d="m20 20-3.5-3.5"/></svg>')
_MENU = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')


def wordmark():
    return '<span class="mk" aria-hidden="true">/</span><span class="wm">get<span class="s">/</span>mcp<span class="s">/</span>index</span>'


def head(preload_display_fonts=True):
    """Assets shared by every page: fonts, stylesheet, no-flash theme init.

    The serif and mono preloads are skipped for the ~36k packed server detail pages (function byte budget);
    their swap is covered by the metric-matched fallback faces in style.css."""
    display = (
        '<link rel="preload" href="/fonts/instrument-serif-latin.woff2" as="font" type="font/woff2" crossorigin>'
        '<link rel="preload" href="/fonts/jetbrains-mono-latin.woff2" as="font" type="font/woff2" crossorigin>'
    ) if preload_display_fonts else ""
    return (
        f'<meta name="theme-color" content="{THEME_DARK}">{ads.meta()}'
        '<link rel="preload" href="/fonts/schibsted-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>'
        + display +
        '<link rel="icon" href="/favicon.svg"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="manifest" href="/manifest.webmanifest"><link rel="stylesheet" href="/style.css">'
        '<link rel="alternate" type="text/plain" title="LLM-readable summary" href="/llms.txt">'
        '<link rel="alternate" type="application/json" title="Machine-readable site summary" href="/.well-known/ai.json">'
        '<script>(function(){var d=document.documentElement,t;try{t=localStorage.getItem("theme");}catch(e){}'
        'if(t!=="light"&&t!=="dark"){try{t=matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";}catch(e){t="dark";}}'
        'd.dataset.theme=t;d.classList.add("js");})();</script>'
    )


def header(active="/"):
    # An explicit "/" (the default) marks Servers. An empty string marks nothing,
    # so About, Privacy, 404 and the AI-app hubs do not light up Servers.
    links = "".join(
        f'<a href="{u}"' + (' aria-current="page" class="on"' if u == active else "") + f'>{html.escape(n)}</a>'
        for n, u in NAV)
    count = f"{SEARCH_COUNT:,} servers" if isinstance(SEARCH_COUNT, int) else "servers"
    return (
        '<header class="hd"><div class="wrap">'
        f'<a class="logo" href="/" aria-label="get/mcp/index home">{wordmark()}</a>'
        f'<nav class="nav" id="sitenav" aria-label="Primary">{links}</nav>'
        f'<a class="kbar" href="/#index" data-search>{_SEARCH}<span>Search <span id="kcount">{count}</span></span><span class="kbd">⌘K</span></a>'
        '<div class="tt" role="group" aria-label="Theme">'
        '<button type="button" class="d" data-theme-toggle data-theme-value="dark" aria-label="Dark theme" aria-pressed="true">'
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z"/></svg></button>'
        '<button type="button" class="l" data-theme-toggle data-theme-value="light" aria-label="Light theme" aria-pressed="false">'
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2"/></svg></button>'
        '</div>'
        f'<a class="ib s" href="/#index" data-search aria-label="Search">{_SEARCH}</a>'
        f'<button class="ib" type="button" data-menu aria-label="Menu" aria-expanded="false" aria-controls="sitenav">{_MENU}</button>'
        '</div></header>'
    )


ORG = "Kymata Labs LLC"
CONTACT = "contact@kymatalabs.com"
TAGLINE = "The searchable official MCP registry. Every server, read daily, with a one-line install."
# Sister products, as listed on the other Kymata Labs sites' footers and /ai pages.
FAMILY = (("Kymata Health", "https://kymatahealth.com", "Evidence-based health publication"),
          ("Keyspoken", "https://keyspoken.com", "On-device dictation for iPhone"),
          ("CrowLingo", "https://crowlingo.org", "American crow call atlas"),
          ("Verse Made Simple", "https://www.versemadesimple.com", "Bible verses in three reading styles"),
          ("PercentEase", "https://www.percentease.com", "Percentage calculator"))
FOOT_NAV = (
    ("Browse", (("Search every server", "/#index"), ("Best MCP servers", "/best-mcp-servers/"), ("Top 100 MCP servers", "/top-mcp-servers/"), ("New MCP servers", "/new-mcp-servers/"), ("MCP clients", "/mcp-clients/"), ("Categories", "/categories/"),
                ("Servers by product", "/servers/"), ("Remote servers", "/remote/"), ("Most installed this week", "/#rank-h"))),
    ("Learn", (("Setup guides", "/guides/"), ("Claude Code", "/claude-code/"), ("Cursor", "/cursor/"), ("Codex", "/codex/"),
               ("ChatGPT", "/chatgpt/"), ("Gemini", "/gemini/"), ("What is an MCP server", "/guides/what-is-an-mcp-server/"), ("Model Context Protocol", "/model-context-protocol/"), ("What is WebMCP", "/what-is-webmcp/"),
               ("MCP config JSON", "/guides/mcp-config-json/"), ("Local vs remote", "/guides/local-vs-remote-mcp-servers/"),
               ("Registry stats", "/stats/"))),
    ("Data", (("State of the MCP registry", "/state-of-mcp/"), ("README badge for maintainers", "/badge/"), ("AI & developer access", "/ai/"), ("llms.txt", "/llms.txt"), ("llms-full.txt", "/llms-full.txt"),
              ("JSON feed", "/feed.json"), ("RSS", "/rss.xml"), ("Sitemap", "/sitemap.xml"))),
    # Highest-demand product hubs (Dec 2026 "<product> mcp" volumes). footer() keeps only hubs this build writes (set_hubs).
    ("Popular products", (("Playwright MCP", "/servers/playwright/"), ("GitHub MCP", "/servers/github/"), ("Git MCP", "/servers/git/"),
                          ("AWS MCP", "/servers/aws/"), ("Slack MCP", "/servers/slack/"), ("Jira & Atlassian MCP", "/servers/jira/"),
                          ("Notion MCP", "/servers/notion/"), ("Figma MCP", "/servers/figma/"), ("Supabase MCP", "/servers/supabase/"),
                          ("PostgreSQL MCP", "/servers/postgres/"))),
    ("Company", (("About", "/about/"), ("Editorial policy", "/editorial-policy/"), ("Corrections", "/corrections/"),
                 ("Advertising", "/advertising/"), ("Terms", "/terms/"), ("Privacy", "/privacy/"), ("Contact", "/contact/"))),
)


HUBS = set()  # product hub slugs (/servers/<slug>/) this build writes


def set_hubs(slugs):
    global HUBS
    HUBS = set(slugs)


def _foot_links(links):
    return [(n, u) for n, u in links if not u.startswith("/servers/") or u == "/servers/" or u.strip("/").split("/")[-1] in HUBS]


def footer(year=None, late=False, path=""):
    import datetime
    year = year or datetime.date.today().year
    phrase = search_phrase()
    cols = "".join(
        f'<div><h2 class="ft-h">{html.escape(h)}</h2><div class="ft-list">'
        + "".join(f'<a href="{u}">{html.escape(n)}</a>' for n, u in kept) + "</div></div>"
        for h, kept in ((h, _foot_links(links)) for h, links in FOOT_NAV) if kept)
    snap = snapshot_label(SNAPSHOT)
    badge = f'<p class="ft-snap"><span class="badge b-ok">{ICON_SHIELD}{html.escape(snap)}</span></p>' if snap else ""
    family = ", ".join(f'<a href="{u}" title="{html.escape(t)}">{html.escape(n)}</a>' for n, u, t in FAMILY[:-1])
    family += f' and <a href="{FAMILY[-1][1]}" title="{html.escape(FAMILY[-1][2])}">{html.escape(FAMILY[-1][0])}</a>'
    trust = "".join(f"<span>{ICON_SHIELD}{html.escape(t)}</span>" for t in (
        "Read from the official MCP registry every day", "Every count carries its snapshot date",
        "Listings are publisher declarations, not safety checks"))
    dock = (
        f'<div class="dock{" late" if late else ""}" id="mobiledock"><form class="search" action="/" method="get" role="search" aria-label="Search from the page bottom">'
        f'{_SEARCH}<input class="q" name="q" type="search" placeholder="{html.escape(phrase)}" aria-label="{html.escape(phrase)}" enterkeyhint="search">'
        f'<button class="go" type="submit" aria-label="Search">{_SEARCH}</button></form></div>'
    )
    return (
        ads.slot("end", path=path) + dock + '<footer class="ft"><div class="wrap">'
        f'<div class="ft-top"><div class="ft-brand"><a class="logo" href="/" aria-label="get/mcp/index home">{wordmark()}</a>'
        f'<p class="ft-tag">{html.escape(TAGLINE)}</p>{badge}</div>'
        f'<nav class="ft-cols" aria-label="Footer">{cols}</nav></div>'
        f'<p class="ft-trust">{trust}</p>'
        f'<div class="ft-fine"><p>More from {ORG}: {family}.</p>'
        f'<p class="ft-base"><span>© {year} {BRAND}, published by {ORG}</span>'
        f'<a href="mailto:{CONTACT}">{CONTACT}</a><span>Rebuilt daily from the official MCP registry</span>'
        '<button type="button" class="ft-btn" data-ad-privacy hidden>Advertising privacy choices</button></p></div>'
        '</div></footer>'
        + ('<script>(function(){var d=document.querySelector(".dock.late");if(!d)return;'
           'var f=function(){d.classList.toggle("gone",scrollY<420)};f();addEventListener("scroll",f,{passive:true})})();</script>' if late else '')
    )


def scripts():
    return '<script src="/site.js" defer></script>' + ads.script()


def terrain(peaks, label=""):
    """A contour-map canvas. peaks: [(x, y, height)] in 0..1 canvas fractions, y from the bottom."""
    data = ",".join(f"[{x:.3f},{y:.3f},{h:.3f}]" for x, y, h in peaks)
    return f'<canvas class="terrain" data-peaks="[{data}]" aria-hidden="true"{(" data-label=" + chr(34) + html.escape(label) + chr(34)) if label else ""}></canvas>'
