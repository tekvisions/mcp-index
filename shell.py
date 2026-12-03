"""Shared site chrome for every page type (Contour Signal design).

One head, header and footer so the brand, fonts, theme and scripts stay identical
across the home page, server pages, hubs and guides. The visible wordmark is
"get/mcp/index"; in text, titles and metadata the brand is the single string
BRAND so it matches the domain.
"""
import html

BRAND = "getmcpindex"
SUFFIX = " | " + BRAND
THEME_DARK = "#0D0C0B"
THEME_LIGHT = "#FAFAF8"

NAV = (("Servers", "/"), ("Best", "/best-mcp-servers/"), ("Categories", "/categories/"), ("Guides", "/guides/"), ("Stats", "/stats/"))
_SEARCH = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/>'
           '<path d="m20 20-3.5-3.5"/></svg>')
_MENU = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')


def wordmark():
    return '<span class="mk" aria-hidden="true">/</span><span class="wm">get<span class="s">/</span>mcp<span class="s">/</span>index</span>'


def head():
    """Assets shared by every page: fonts, stylesheet, no-flash theme init."""
    return (
        f'<meta name="theme-color" content="{THEME_DARK}">'
        '<link rel="preload" href="/fonts/schibsted-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>'
        '<link rel="icon" href="/favicon.svg"><link rel="manifest" href="/manifest.webmanifest"><link rel="stylesheet" href="/style.css">'
        '<script>(function(){var d=document.documentElement,t;try{t=localStorage.getItem("theme");}catch(e){}'
        'if(t!=="light"&&t!=="dark"){try{t=matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";}catch(e){t="dark";}}'
        'd.dataset.theme=t;d.classList.add("js");})();</script>'
    )


def header(active=""):
    if active in ("", "/"):
        active = "/"
    links = "".join(
        f'<a href="{u}"' + (' aria-current="page"' if u == active else "") + f'>{html.escape(n)}</a>' for n, u in NAV)
    return (
        '<header class="hd"><div class="wrap">'
        f'<a class="logo" href="/" aria-label="get/mcp/index home">{wordmark()}</a>'
        f'<nav class="nav" id="sitenav" aria-label="Primary">{links}</nav>'
        f'<a class="kbar" href="/#index" data-search>{_SEARCH}<span>Search <span id="kcount">servers</span></span><span class="kbd">⌘K</span></a>'
        '<div class="tt" role="group" aria-label="Theme">'
        '<button type="button" class="d" data-theme-toggle data-theme-value="dark" aria-label="Dark theme" aria-pressed="true">'
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z"/></svg></button>'
        '<button type="button" class="l" data-theme-toggle data-theme-value="light" aria-label="Light theme" aria-pressed="false">'
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2"/></svg></button>'
        '</div>'
        f'<a class="ib s" href="/#index" data-search aria-label="Search">{_SEARCH}</a>'
        f'<button class="ib" type="button" data-menu aria-label="Menu">{_MENU}</button>'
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
    ("Browse", (("Search every server", "/#index"), ("Best MCP servers", "/best-mcp-servers/"), ("Categories", "/categories/"),
                ("Servers by product", "/servers/"), ("Remote servers", "/remote/"), ("Most installed this week", "/#rank-h"))),
    ("Learn", (("Setup guides", "/guides/"), ("Claude Code", "/claude-code/"), ("Cursor", "/cursor/"), ("Codex", "/codex/"),
               ("ChatGPT", "/chatgpt/"), ("Gemini", "/gemini/"), ("What is an MCP server", "/guides/what-is-an-mcp-server/"),
               ("MCP config JSON", "/guides/mcp-config-json/"), ("Local vs remote", "/guides/local-vs-remote-mcp-servers/"),
               ("Registry stats", "/stats/"))),
    ("Data", (("AI & developer access", "/ai/"), ("llms.txt", "/llms.txt"), ("llms-full.txt", "/llms-full.txt"),
              ("JSON feed", "/feed.json"), ("RSS", "/rss.xml"), ("Sitemap", "/sitemap.xml"))),
    ("Company", (("About", "/about/"), ("Editorial policy", "/editorial-policy/"), ("Corrections", "/corrections/"),
                 ("Advertising", "/advertising/"), ("Terms", "/terms/"), ("Privacy", "/privacy.html"), ("Contact", "/contact/"))),
)


def footer(year=None):
    import datetime
    year = year or datetime.date.today().year
    cols = "".join(
        f'<div class="foot-col"><h2>{html.escape(h)}</h2><ul>'
        + "".join(f'<li><a href="{u}">{html.escape(n)}</a></li>' for n, u in links) + "</ul></div>"
        for h, links in FOOT_NAV)
    fam = [f'<a href="{u}" title="{html.escape(d)}">{html.escape(n)}</a>' for n, u, d in FAMILY]
    family = ", ".join(fam[:-1]) + " and " + fam[-1]
    dock = (
        '<div class="dock" id="mobiledock"><form class="search" action="/" method="get" role="search">'
        f'{_SEARCH}<input class="q" name="q" type="search" placeholder="Search servers" aria-label="Search servers" enterkeyhint="search">'
        f'<button class="go" type="submit" aria-label="Search">{_SEARCH}</button></form></div>'
    )
    return (
        dock + '<footer class="site-foot"><div class="wrap">'
        f'<div class="foot-top"><a class="brand" href="/" aria-label="get/mcp/index home">{wordmark()}</a>'
        f'<p class="foot-tag">{html.escape(TAGLINE)}</p></div>'
        f'<nav class="foot-cols" aria-label="Footer">{cols}</nav>'
        '<ul class="foot-trust" aria-label="How we work"><li>Read from the official MCP registry every day</li>'
        '<li>Every count carries its snapshot date</li><li>Listings are publisher declarations, not safety checks</li></ul>'
        '<div class="foot-base">'
        f'<p>More from {ORG}: {family}.</p>'
        f'<p class="foot-legal"><span>© {year} {BRAND}, published by {ORG}</span>'
        f'<a href="mailto:{CONTACT}">{CONTACT}</a><span id="footgen">Rebuilt daily from the MCP registry</span>'
        '<button type="button" class="link-btn" data-ad-privacy hidden>Advertising privacy choices</button></p>'
        '</div></div></footer>'
    )


def scripts():
    return '<script src="/site.js" defer></script>'


def terrain(peaks, label=""):
    """A contour-map canvas. peaks: [(x, y, height)] in 0..1 canvas fractions, y from the bottom."""
    data = ",".join(f"[{x:.3f},{y:.3f},{h:.3f}]" for x, y, h in peaks)
    return f'<canvas class="terrain" data-peaks="[{data}]" aria-hidden="true"{(" data-label=" + chr(34) + html.escape(label) + chr(34)) if label else ""}></canvas>'
