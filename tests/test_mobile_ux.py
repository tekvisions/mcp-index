"""Mobile search and server-page layout regressions (390px)."""
import json
import pathlib
import re
import tempfile
import unittest

import build_data
from render_catalog import render

ROOT = pathlib.Path(__file__).resolve().parents[1]


def css():
    return (ROOT / "style.css").read_text()


def home():
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d)
        data = {
            "generated_at": "2026-12-03T00:00:00Z",
            "category_counts": {"Browser Automation": 3, "Databases": 2, "Other": 9},
            "top": [{
                "slug": "io-github-microsoft-playwright-mcp",
                "name": "io.github.microsoft/playwright-mcp",
                "title": "Playwright MCP",
                "description": "browser",
                "category": "Browser Automation",
                "npm_weekly": 100,
                "npm_fetched": "2026-12-02",
                "claude_code": "claude mcp add x",
            }],
            "servers": [{"name": "x/1", "title": "S", "updated_at": "2026-12-02", "description": "d", "category": "Databases"}],
        }
        (p / "data.json").write_text(json.dumps(data))
        render(p, (ROOT / "index.source.html").read_text())
        return (p / "index.html").read_text()


def detail(**extra):
    server = {
        "name": "io.github.upstash/context7",
        "title": "Context7",
        "description": "Up-to-date docs",
        "category": "Docs & Knowledge",
        "transport": "Remote",
        "is_new": True,
        "repository": "https://github.com/upstash/context7",
        "website": "https://context7.com",
        "updated_at": "2026-12-03T00:00:00Z",
        "version": "1.0.0",
    }
    server.update(extra)
    pages = {}
    build_data.generate_details({"servers": [server], "generated_date": "2026-12-03"}, page_sink=lambda slug, body: pages.__setitem__(slug, body.decode()))
    return next(iter(pages.values()))


class MobileSearch(unittest.TestCase):
    def test_active_query_collapses_the_category_cloud_on_mobile_only(self):
        text = css()
        self.assertRegex(
            text,
            r"@media\(max-width:820px\)\{html\.is-searching \.filterbar,html\.is-searching \.cat-browse\{display:none\}\}",
        )
        # desktop keeps the pills; the hide rule is not global
        self.assertNotRegex(text, r"(?<!\{)html\.is-searching \.filterbar\{display:none\}")

    def test_category_links_stay_in_the_page_but_do_not_stack_three_clouds(self):
        page = home()
        self.assertIn('href="/category/browser-automation/"', page)
        self.assertIn('href="/category/databases/"', page)
        self.assertEqual(page.count('<details class="cat-browse">'), 1)
        self.assertIn("<summary>Browse by category</summary>", page)
        self.assertIn('aria-label="Browse by category"', page)
        text = css()
        self.assertIn("@media(min-width:821px){.cat-browse summary{display:none}.cat-browse .filters{display:flex!important}}", text)
        self.assertIn("@media(max-width:820px){.filters,.toggles{flex-wrap:nowrap;overflow-x:auto}}", text)
        self.assertIn("@media(max-width:820px){.cat-browse:not([open]) .filters{display:none}}", text)

    def test_homepage_mobile_chrome(self):
        page = home()
        self.assertNotIn("Point at a row", page)
        self.assertIn("Bars to scale.", page)
        self.assertNotIn("canvas class=\"terrain\"", page)
        self.assertIn('class="dock late"', page)
        self.assertIn('<time datetime="2026-12-02">2026-12-02</time>', page)
        text = css()
        self.assertIn("time{white-space:nowrap}", text)
        self.assertNotIn(".hero .strip-in{min-height:500px}", text)
        self.assertIn(".hero .strip-in{min-height:0;padding-top:24px;justify-content:flex-start}", text)
        self.assertIn("-webkit-line-clamp:2", text)
        self.assertRegex(text, r"@media\(max-width:820px\)\{[^}]*\.chip\{min-height:44px\}")

    def test_open_mobile_menu_uses_an_opaque_surface(self):
        """The dropdown sits outside .hd, so a translucent --hd fill lets page content bleed through."""
        text = css()
        rule = re.search(r"\.hd\.menu-open \.nav\{([^}]*)\}", text)
        self.assertIsNotNone(rule, "mobile open-menu rule is missing")
        body = rule.group(1)
        self.assertIn("background:var(--bg)", body)
        self.assertNotIn("background:var(--hd)", body)

    def test_home_hero_client_pills_wrap_and_search_placeholder_fits(self):
        """GMI-26: at 390px, .scrollx clips ChatGPT mid-word and the long #hq placeholder clips mid-word."""
        page = home()
        hero = page.split('id="home-hero"')[1].split("</section>")[0]
        pills = re.search(
            r'<div class="([^"]+)" style="margin-top:16px">\s*'
            r'<a class="pill ai" href="/claude-code/">Claude Code</a>',
            hero,
        )
        self.assertIsNotNone(pills, "home hero client pills container is missing")
        classes = pills.group(1).split()
        self.assertNotIn("scrollx", classes)
        self.assertIn("chips", classes)
        self.assertIn(".chips{display:flex;flex-wrap:wrap;gap:8px}", css())
        for href, label in (
            ("/claude-code/", "Claude Code"),
            ("/cursor/", "Cursor"),
            ("/codex/", "Codex"),
            ("/chatgpt/", "ChatGPT"),
            ("/gemini/", "Gemini"),
            ("/guides/", "Windsurf"),
        ):
            self.assertIn(f'<a class="pill ai" href="{href}">{label}</a>', hero)
        placeholder = re.search(r'<input class="q" id="hq"[^>]*placeholder="([^"]*)"', hero)
        self.assertIsNotNone(placeholder, "home hero search #hq is missing")
        text = placeholder.group(1)
        self.assertLessEqual(len(text), 30, text)
        self.assertNotRegex(text, r"\b(ble|blende)$")
        self.assertTrue(text.endswith("…") or text.endswith("..."), text)


class ServerPage(unittest.TestCase):
    def test_new_badge_is_outside_the_heading_and_title(self):
        page = detail()
        h1 = re.search(r"<h1>(.*?)</h1>", page, re.S).group(1)
        title = re.search(r"<title>(.*?)</title>", page, re.S).group(1)
        self.assertIn("Context7", h1)
        self.assertNotIn("New this week", h1)
        self.assertNotIn("New this week", title)
        self.assertRegex(page, r"</h1>\s*<p class=\"new-flag\"><span class=\"new\">New this week</span></p>")

    def test_action_links_have_gap_and_tap_height(self):
        page = detail()
        actions = re.search(r'<div class="d-actions">(.*?)</div>', page, re.S).group(1)
        self.assertGreaterEqual(actions.count("<a "), 3)
        self.assertIn("Source", actions)
        self.assertIn("Install in one line", page)
        self.assertNotIn('canvas class="terrain"', page)
        self.assertIn('class="mark"', page)
        text = css()
        self.assertIn(".d-actions{display:flex;flex-wrap:wrap;gap:12px 16px;", text)
        self.assertIn(".d-actions a{min-height:44px;", text)

    def test_install_rises_on_mobile_and_stats_are_inset(self):
        text = css()
        self.assertIn(".d-main{display:flex;flex-direction:column}#install{order:-1}", text)
        self.assertIn(".d-side{order:-1}", text)
        self.assertIn(".d-layout:has(#install) .d-side{order:1}", text)
        self.assertRegex(text, r"@media\(max-width:720px\)\{[^}]*\.d-stats\{padding-inline:16px\}")


class ServerHeroPolish(unittest.TestCase):
    def test_summit_stats_share_the_hero_gutter(self):
        text = css()
        self.assertIn(".summit-figs{padding-inline:40px}", text)
        self.assertRegex(text, r"@media\(max-width:720px\)\{[^}]*\.summit-figs\{[^}]*margin-inline:16px")
        self.assertNotIn(".summit-figs{position:static;text-align:left;padding:12px 0 0;background:none}", text)

    def test_byline_drops_unknown_freshness_and_dangling_separators(self):
        page = detail(transport="Local", health="unknown", registries=["npm"],
                      packages=[{"registryType": "npm", "identifier": "@upstash/context7", "transport": {"type": "stdio"}}])
        self.assertNotIn("Unknown freshness", page)
        ns = re.search(r'class="mono dim">(.*?)</div>', page, re.S).group(1)
        meta = re.sub(r"<[^>]+>", "", ns).strip()
        self.assertTrue(meta)
        self.assertFalse(meta.startswith("·"), meta)
        self.assertFalse(meta.endswith("·"), meta)
        self.assertNotIn("· ·", meta)
        self.assertIn("Local", page)
        self.assertIn(">CN<", page)
        known = detail(health="active", transport="Remote")
        self.assertIn("Registry updated within 30 days", known)
        self.assertNotIn("· ·", known)
        self.assertNotIn("Unknown freshness", known)

    def test_install_sits_closer_under_the_hero_on_a_phone(self):
        text = css()
        self.assertRegex(text, r"@media\(max-width:640px\)\{[^}]*\.detail \.d-layout\{padding-top:8px\}")
        self.assertRegex(text, r"@media\(max-width:640px\)\{[^}]*#install\{margin-top:0\}")


if __name__ == "__main__":
    unittest.main()
