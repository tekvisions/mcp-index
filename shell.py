"""Shared site chrome for every page type (Contour Signal design).

One head, header and footer so the brand, fonts, theme and scripts stay identical
across the home page, server pages, hubs and guides. The visible wordmark is
"get/mcp/index"; in text, titles and metadata the brand is the single string
BRAND so it matches the domain.
"""
import html

BRAND = "getmcpindex"
SUFFIX = " | " + BRAND
THEME_DARK = "#0F445C"
THEME_LIGHT = "#F4EEE6"

NAV = (("Categories", "/categories/"), ("Remote servers", "/remote/"), ("Setup guides", "/guides/"), ("Registry stats", "/stats/"))


def wordmark():
    return ('<span class="wm">get<span class="wm-s">/</span><span class="wm-m">mcp</span>'
            '<span class="wm-s">/</span>index</span>')


def head():
    """Assets shared by every page: fonts, stylesheet, no-flash theme init."""
    return (
        f'<meta name="theme-color" content="{THEME_DARK}">'
        '<link rel="preload" href="/fonts/schibsted-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>'
        '<link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="/style.css">'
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


def footer():
    return (
        '<footer class="site-foot"><div class="wrap">'
        f'<p>{BRAND} reads the <a href="https://registry.modelcontextprotocol.io/" rel="noopener">official MCP registry</a> every day. '
        'Listings are what publishers declare, not safety or availability checks. A <a href="https://kymatalabs.com/">Kymata Labs</a> index.</p>'
        '<nav class="foot-links" aria-label="Site"><a href="/">Search</a><a href="/categories/">Categories</a><a href="/remote/">Remote</a>'
        '<a href="/guides/">Guides</a><a href="/stats/">Stats</a><a href="/llms.txt">llms.txt</a><a href="/privacy.html">Privacy</a></nav>'
        '</div></footer>'
    )


def scripts():
    return '<script src="/site.js" defer></script>'


def terrain(peaks, label=""):
    """A contour-map canvas. peaks: [(x, y, height)] in 0..1 canvas fractions, y from the bottom."""
    data = ",".join(f"[{x:.3f},{y:.3f},{h:.3f}]" for x, y, h in peaks)
    return f'<canvas class="terrain" data-peaks="[{data}]" aria-hidden="true"{(" data-label=" + chr(34) + html.escape(label) + chr(34)) if label else ""}></canvas>'
