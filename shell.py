"""Shared site chrome for every page type (Contour Signal design).

One head, header and footer so the brand, fonts, theme and scripts stay identical
across the home page, server pages, hubs and guides. The visible wordmark is
"get/mcp/index"; in text, titles and metadata the brand is the single string
BRAND so it matches the domain.
"""
import html

BRAND = "getmcpindex"
SUFFIX = " | " + BRAND
THEME_DARK = "#0B3548"
THEME_LIGHT = "#EFE8DE"

NAV = (("Categories", "/categories/"), ("Remote servers", "/remote/"), ("Setup guides", "/guides/"), ("Registry stats", "/stats/"))


def wordmark():
    return ('<span class="wm">get<span class="wm-s">/</span><span class="wm-m">mcp</span>'
            '<span class="wm-s">/</span>index</span>')


def head():
    """Assets shared by every page: fonts, stylesheet, no-flash theme init."""
    return (
        f'<meta name="theme-color" content="{THEME_DARK}">'
        '<link rel="preload" href="/fonts/schibsted-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>'
        '<link rel="icon" href="/favicon.svg"><link rel="manifest" href="/manifest.webmanifest"><link rel="stylesheet" href="/style.css">'
        '<script>(function(){var d=document.documentElement;try{var t=localStorage.getItem("theme");'
        'd.dataset.theme=t==="light"?"light":"dark";}catch(e){d.dataset.theme="dark";}d.classList.add("js");})();</script>'
    )


def header(active=""):
    links = "".join(
        f'<a href="{u}"' + (' aria-current="page"' if u == active else "") + f'>{html.escape(n)}</a>' for n, u in NAV)
    return (
        '<header class="site"><div class="wrap site-in">'
        f'<a class="brand" href="/" aria-label="get/mcp/index home">{wordmark()}</a>'
        f'<nav class="site-nav" aria-label="Primary">{links}</nav>'
        '<a class="site-search" href="/#index" data-search>Search <kbd>⌘K</kbd></a>'
        '<button class="theme" type="button" data-theme-toggle aria-label="Theme dark, switch to light"><span class="theme-track" aria-hidden="true"><span class="theme-knob"></span></span><span class="theme-name">dark</span></button>'
        '</div></header>'
    )


ORG = "Kymata Labs LLC"
CONTACT = "contact@kymatalabs.com"
TAGLINE = "Every server in the official MCP registry, read daily, with a one-line install."
# Sister products, as listed on the other Kymata Labs sites' footers and /ai pages.
FAMILY = (("Kymata Health", "https://kymatahealth.com", "Evidence-based health publication"),
          ("Keyspoken", "https://keyspoken.com", "On-device dictation for iPhone"),
          ("CrowLingo", "https://crowlingo.org", "American crow call atlas"),
          ("Verse Made Simple", "https://www.versemadesimple.com", "Bible verses in three reading styles"),
          ("PercentEase", "https://www.percentease.com", "Percentage calculator"))
FOOT_NAV = (
    ("Browse", (("Search every server", "/#index"), ("Categories", "/categories/"), ("Servers by product", "/servers/"),
                ("Remote servers", "/remote/"), ("Most installed this week", "/#rank-h"))),
    ("Learn", (("Setup guides", "/guides/"), ("What is an MCP server", "/guides/what-is-an-mcp-server/"),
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
    return (
        '<footer class="site-foot"><div class="wrap">'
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
