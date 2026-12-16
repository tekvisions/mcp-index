"""/badge/: the "Listed on getmcpindex" README badge for maintainers.

The badge itself is served by the API function (api/badge.js) at
/badge/listed/<slug>.svg and /badge/listed-dark/<slug>.svg for every server in
the build's catalog, so the release does not grow by one file per server.
"""
import pathlib

import shell
from build_data import display_name
from hubs import esc, clamp, page

SITE = "https://getmcpindex.com"
WIDTH, HEIGHT = 150, 20  # must match api/badge.js


def snippets(slug):
    """Markdown, HTML and theme-aware HTML for one server slug (absolute URLs; the link is a plain followed link)."""
    page_url = f"{SITE}/s/{slug}"
    light = f"{SITE}/badge/listed/{slug}.svg"
    dark = f"{SITE}/badge/listed-dark/{slug}.svg"
    md = f"[![Listed on getmcpindex]({light})]({page_url})"
    html = f'<a href="{page_url}"><img src="{light}" alt="Listed on getmcpindex" width="{WIDTH}" height="{HEIGHT}"></a>'
    themed = (f'<a href="{page_url}"><picture><source media="(prefers-color-scheme: dark)" srcset="{dark}">'
              f'<img src="{light}" alt="Listed on getmcpindex" width="{WIDTH}" height="{HEIGHT}"></picture></a>')
    return md, html, themed


def code(label, text, aria):
    return (f'<div class="run-head"><span class="run-label">{esc(label)}</span></div>'
            f'<pre class="code" data-copy="{esc(text)}"><code tabindex="0">{esc(text)}</code>'
            f'<button class="copy" type="button" aria-label="{esc(aria)}">{shell.ICON_COPY}<span>Copy</span></button></pre>')


def write(static, data):
    shell.bind(data)
    static = pathlib.Path(static)
    day = data["generated_date"]
    rows = data.get("servers") or []
    example = next((x for x in sorted(rows, key=lambda x: -(x.get("npm_weekly") or 0)) if x.get("slug")), None)
    slug = example["slug"] if example else "your-server-slug"
    name = display_name(example.get("title"), example.get("name")) if example else "your server"
    md, html, themed = snippets("YOUR-SLUG")
    url = SITE + "/badge/"
    preview = (f'<div class="bdg-prev">'
               f'<figure class="bdg-tile light"><img src="/badge/listed/{esc(slug)}.svg" alt="Listed on getmcpindex badge, light" width="{WIDTH}" height="{HEIGHT}"><figcaption>Light</figcaption></figure>'
               f'<figure class="bdg-tile dark"><img src="/badge/listed-dark/{esc(slug)}.svg" alt="Listed on getmcpindex badge, dark" width="{WIDTH}" height="{HEIGHT}"><figcaption>Dark</figcaption></figure></div>')
    faq = [("Does the badge track visitors?", "No. It is a static SVG served from our CDN with no script and no cookies. We do not log who views it."),
           ("Which servers can use it?", f"Any server listed on getmcpindex: active in the official MCP registry and updated within the last 120 days. If a server drops out of the listing, its badge URL returns 404, so the badge never claims a listing that is no longer true."),
           ("Is the link followed?", "Yes. The badge links to your server's page on getmcpindex with a normal link, and your page links back to your repository and package."),
           ("I already use the rank badge. Does it still work?", "Yes. Existing /badge/<slug>.svg rank badges keep resolving. The listed badge is the one we recommend for new READMEs because it does not change every day.")]
    body = (f'<h1>Add the getmcpindex badge to your README</h1>'
            f'<p class="d-desc"><strong>Show that your MCP server is listed in the searchable official MCP registry.</strong> The badge is one small image and one plain link to your server\'s page on getmcpindex: no script, no tracking, no account.</p>'
            f'<section class="d-card" id="preview"><h2 class="d-h">What it looks like</h2><p>Shown for {esc(name)}. Both versions are {WIDTH}×{HEIGHT} pixels.</p>{preview}</section>'
            '<section class="d-card" id="get"><h2 class="d-h">Get your snippet</h2>'
            '<ol class="steps"><li>Find your server: <a href="/#index">search getmcpindex</a> and open its page.</li>'
            '<li>Scroll to <b>Add the badge to your README</b>. The Markdown and HTML there already contain your link.</li>'
            '<li>Paste it near the top of your README, next to your other badges.</li></ol>'
            '<p>Or build it yourself: replace <code class="ic">YOUR-SLUG</code> with the last part of your server page URL, <code class="ic">getmcpindex.com/s/YOUR-SLUG</code>.</p>'
            + code("Markdown", md, "Copy Markdown snippet") + code("HTML", html, "Copy HTML snippet")
            + code("HTML, follows the reader's light or dark theme", themed, "Copy theme-aware HTML snippet")
            + '</section>'
            '<section class="d-card" id="details"><h2 class="d-h">Details</h2><ul>'
            '<li>Light: <code class="ic">/badge/listed/YOUR-SLUG.svg</code>. Dark: <code class="ic">/badge/listed-dark/YOUR-SLUG.svg</code>.</li>'
            '<li>GitHub READMEs support the theme-aware <code class="ic">&lt;picture&gt;</code> version, so readers in dark mode get the dark badge.</li>'
            '<li>Badges are cached at the edge for a day. Listings come from the daily snapshot of the official registry.</li></ul></section>'
            '<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
            + "".join(f'<h3 class="bdg-q">{esc(q)}</h3><p>{esc(a)}</p>' for q, a in faq)
            + '</section>'
            '<p class="run-note">See also the weekly <a href="/state-of-mcp/">State of the MCP registry</a> report.</p>')
    ld_faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    desc = clamp("Add a \"Listed on getmcpindex\" badge to your MCP server's README: copy-paste Markdown or HTML, light and dark versions, one plain link to your server page.")
    dest = static / "badge" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page("README Badge for MCP Servers: Listed on getmcpindex" + shell.SUFFIX, desc, url,
                         [("Home", SITE + "/"), ("README badge", url)], body, [ld_faq]))
    return [(url, day)]
