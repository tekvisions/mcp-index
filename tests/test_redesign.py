"""Shared shell, self-hosted fonts, brand in titles, Concept D home without a contour map."""
import json, pathlib, re, tempfile, unittest

import build_data, hubs, release_pipeline, shell
from render_catalog import render

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOP = [{"slug": "io-github-microsoft-playwright-mcp", "name": "io.github.microsoft/playwright-mcp", "title": "Playwright", "description": "Playwright Tools for MCP",
        "category": "Browser Automation", "transport": "Local", "npm_weekly": 9076986, "npm_fetched": "2026-11-30",
        "claude_code": "claude mcp add --transport stdio playwright-mcp -- npx -y @playwright/mcp"},
       {"slug": "io-github-upstash-context7", "name": "io.github.upstash/context7", "title": "Context7", "description": "Up-to-date docs <b>",
        "category": "Docs & Knowledge", "transport": "Remote", "npm_weekly": 1262754, "npm_fetched": "2026-11-30", "claude_code": None}]


def home_pages(top):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d)
        data = {"generated_at": "2026-12-01T05:00:00Z", "category_counts": {"Browser Automation": 3, "Other": 9, "Databases": 2},
                "top": top, "servers": [{"name": f"x/{n}", "title": f"S{n}", "updated_at": "2026-12-01"} for n in range(130)]}
        (p / "data.json").write_text(json.dumps(data))
        render(p, (ROOT / "index.source.html").read_text())
        return (p / "index.html").read_text(), (p / "catalog/2/index.html").read_text()


class Shell(unittest.TestCase):
    def test_header_carries_the_m1_wordmark_and_one_brand_string(self):
        h = shell.header("/stats/")
        self.assertIn('aria-label="get/mcp/index home"', h)
        self.assertIn('<span class="mk" aria-hidden="true">/</span>', h)
        self.assertIn('get<span class="s">/</span>mcp<span class="s">/</span>index', h)
        self.assertIn('href="/stats/" aria-current="page"', h)
        self.assertEqual(shell.SUFFIX, " | getmcpindex")

    def test_no_page_type_loads_google_fonts(self):
        page = hubs.page("T" + shell.SUFFIX, "d", hubs.SITE + "/remote/", [("Home", hubs.SITE + "/"), ("Remote", hubs.SITE + "/remote/")], "<h1>Remote</h1><p>x</p>")
        home, _ = home_pages(TOP)
        for text in (page, home):
            self.assertNotIn("fonts.googleapis", text)
            self.assertIn("/fonts/schibsted-grotesk-latin.woff2", text)
            self.assertIn('<script src="/site.js" defer></script>', text)

    def test_hub_heading_has_no_contour_strip(self):
        page = hubs.page("T", "d", hubs.SITE + "/stats/", [("Home", hubs.SITE + "/")], "<h1>Stats</h1><p>body</p>")
        self.assertNotIn('<canvas class="terrain"', page)
        self.assertIn("<h1>Stats</h1>", page)
        self.assertIn('href="/stats/" aria-current="page"', page)
        self.assertIn('class="dock"', page)


class Home(unittest.TestCase):
    def test_ranking_rows_are_bars_and_copy_real_commands(self):
        home, page2 = home_pages(TOP)
        self.assertEqual(re.findall(r'data-rank="(\d)"', home), ["0", "1"])
        self.assertIn('data-copy="claude mcp add --transport stdio playwright-mcp -- npx -y @playwright/mcp"', home)
        self.assertEqual(home.count(">Install</button>"), 1)
        self.assertIn("9,076,986", home)
        self.assertIn('style="width:100%"', home)
        self.assertIn('style="width:14%"', home)
        rank = home.split('id="rank-h"')[1].split("</section>")[0]
        self.assertIn("&lt;b&gt;", rank)
        self.assertNotIn("docs <b>", rank)
        self.assertNotIn('canvas class="terrain"', home)
        self.assertIn('class="mk"', home)
        self.assertIn("Context7", home.split("termcard")[1])
        self.assertRegex(home, r'<a class="chip" href="/category/browser-automation/">Browser Automation<span class="n">[0-9,]+</span></a>')
        self.assertNotIn('id="home-hero"', page2)
        self.assertNotIn('id="rank-h"', page2)
        hero = home.split('id="home-hero"')[1].split('id="rank-h"')[0]
        self.assertIn('<button class="go" type="submit" aria-label="Search"><svg', hero)
        css = (ROOT / "style.css").read_text()
        self.assertIn(".search .go span{display:none}", css)
        self.assertIn(".termcard .tabs{background:#141312", css)
        self.assertIn(".termcard .tabs>span.on{background:#23201E;color:#F7F5F0", css)

    def test_without_signals_the_ranking_is_left_out(self):
        home, _ = home_pages([])
        self.assertNotIn('id="rank-h"', home)
        self.assertNotIn('canvas class="terrain"', home)

    def test_top_installed_ranks_by_weekly_npm_downloads(self):
        rows = [{"slug": "a", "name": "io.github.x/a", "title": "A", "npm_weekly": 10, "packages": [{"registryType": "npm", "identifier": "a", "transport": {"type": "stdio"}}]},
                {"slug": "b", "name": "io.github.x/b", "title": "B", "npm_weekly": 500},
                {"slug": "c", "name": "io.github.x/c", "title": "C"}]
        top = release_pipeline.top_installed(rows)
        self.assertEqual([x["slug"] for x in top], ["b", "a"])


class Assets(unittest.TestCase):
    def test_new_assets_ship_and_csp_allows_only_self_hosted_fonts(self):
        for name in ("site.js", "terrain.js", "fonts/schibsted-grotesk-latin.woff2", "fonts/fragment-mono-latin.woff2"):
            self.assertIn(name, release_pipeline.ASSETS)
            self.assertTrue((ROOT / name).is_file(), name)
        csp = json.loads((ROOT / "vercel.json").read_text())["headers"][0]["headers"][0]["value"]
        self.assertIn("font-src 'self'", csp)
        self.assertNotIn("googleapis", csp)

    def test_motion_respects_reduced_motion(self):
        css = (ROOT / "style.css").read_text()
        self.assertIn("prefers-reduced-motion:reduce", css)
        self.assertEqual(css.count("@font-face"), 8)  # 5 web fonts + 3 metric-matched fallbacks
        self.assertIn(':root[data-theme="light"]', css)
        for name in ("terrain.js", "site.js"):
            self.assertIn("prefers-reduced-motion: reduce", (ROOT / name).read_text())
        self.assertIn("IntersectionObserver", (ROOT / "terrain.js").read_text())


class FontSwapLayoutShift(unittest.TestCase):
    """The web-font swap must not move the page (mobile Lighthouse CLS was 0.212 on /)."""

    CSS = (ROOT / "style.css").read_text()

    def face(self, family, style=None):
        for m in re.finditer(r"@font-face\{([^}]*)\}", self.CSS):
            body = m.group(1)
            if f'font-family:"{family}"' in body and (style is None or f"font-style:{style}" in body):
                return body
        self.fail(f"no @font-face for {family} {style}")

    def test_serif_and_mono_have_metric_matched_fallback_faces(self):
        for family, style in (("Instrument Serif Fallback", "normal"), ("Instrument Serif Fallback", "italic"), ("JetBrains Mono Fallback", None)):
            body = self.face(family, style)
            self.assertIn("src:local(", body, family)
            for prop in ("size-adjust:", "ascent-override:", "descent-override:", "line-gap-override:"):
                self.assertIn(prop, body, f"{family} {style} needs {prop}")

    def test_font_stacks_put_the_fallback_face_right_after_the_web_font(self):
        self.assertIn('--serif:"Instrument Serif","Instrument Serif Fallback",', self.CSS)
        self.assertIn('--mono:"JetBrains Mono","JetBrains Mono Fallback",', self.CSS)

    def test_every_page_preloads_the_serif_and_mono_fonts(self):
        head = shell.head()
        for name in ("schibsted-grotesk-latin", "instrument-serif-latin", "jetbrains-mono-latin"):
            self.assertRegex(head, rf'<link rel="preload" href="/fonts/{name}\.woff2" as="font" type="font/woff2" crossorigin>')

    def test_packed_server_detail_pages_skip_the_two_extra_preloads(self):
        # ~36k detail pages sit inside the 220 MB function budget; two more preload links (~224 B each page)
        # pushed the daily build over it (ReleaseError: Function package byte budget exceeded).
        slim = shell.head(preload_display_fonts=False)
        self.assertIn("schibsted-grotesk-latin", slim)
        for name in ("instrument-serif-latin", "jetbrains-mono-latin"):
            self.assertNotIn(name, slim)
        src = (ROOT / "build_data.py").read_text()
        self.assertIn("shell.head(preload_display_fonts=False)", src)

    def test_web_fonts_still_swap_and_nothing_else_changed(self):
        self.assertIn("font-display:swap", self.face("Instrument Serif"))
        self.assertIn("font-display:swap", self.face("JetBrains Mono"))


if __name__ == "__main__":
    unittest.main()
