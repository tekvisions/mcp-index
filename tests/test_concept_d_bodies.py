"""Concept D bodies that the live parity audit found still unported."""
import pathlib
import re
import tempfile
import unittest

import ai_page
import build_data
import guides
import hubs
import intent_pages
import shell
import trust_pages

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _data():
    local = {
        "name": "io.github.microsoft/playwright-mcp", "title": "Playwright MCP", "slug": "io-github-microsoft-playwright-mcp",
        "description": "Playwright Tools for MCP", "category": "Browser Automation", "transport": "Local",
        "updated_at": "2026-11-18T00:00:00Z", "npm_weekly": 100, "npm_fetched": "2026-12-02",
        "registries": ["npm"], "version": "0.0.86",
        "packages": [{"registryType": "npm", "identifier": "@playwright/mcp", "transport": {"type": "stdio"}}],
        "pkg_ids": {"npm": "@playwright/mcp"},
        "repository": "https://github.com/microsoft/playwright-mcp",
        "github": {"stars": 40, "forks": 3, "pushed_at": "2026-12-01T00:00:00Z", "license": "Apache-2.0", "fetched": "2026-12-02"},
    }
    remote = {
        "name": guides.REMOTE_EXAMPLE, "title": "GitHub", "slug": "io-github-github-github-mcp-server",
        "description": "GitHub issues and pull requests", "category": "Code & Git", "transport": "Remote",
        "updated_at": "2026-11-30T00:00:00Z", "npm_weekly": 50, "npm_fetched": "2026-12-02",
        "remotes": [{"type": "streamable-http", "url": "https://api.githubcopilot.com/mcp/",
                     "headers": [{"name": "Authorization", "isRequired": True, "isSecret": True}]}],
    }
    return {
        "generated_date": "2026-12-04", "generated_at": "2026-12-04T03:00:36+00:00",
        "registry_records": 83269, "server_count": 2, "servers": [local, remote], "extended": [],
        "deleted_count": 1, "deprecated_count": 1, "outside_window_count": 4, "new_this_week": 1,
        "category_counts": {"Browser Automation": 1, "Code & Git": 1},
    }


class DatesAndChrome(unittest.TestCase):
    def test_iso_dates_render_for_humans(self):
        self.assertEqual(shell.human_day("2026-12-04"), "Dec 4, 2026")
        self.assertEqual(shell.human_at("2026-12-04T03:00:36+00:00"), "Dec 4 at 3:00 UTC")

    def test_empty_active_does_not_mark_servers_current(self):
        home = shell.header("/")
        self.assertIn('href="/" aria-current="page"', home)
        self.assertIn('class="on"', home)
        shell.SEARCH_COUNT = None
        none = shell.header("")
        self.assertNotIn('aria-current="page"', none)
        self.assertIn(">servers</span>", none)

    def test_footer_matches_the_mock_columns_and_privacy_path(self):
        shell.bind(_data())
        foot = shell.footer()
        self.assertIn('class="ft"', foot)
        self.assertNotIn("<ul>", foot)
        self.assertIn('href="/privacy/"', foot)
        self.assertIn("Snapshot Dec 4, 2026", foot)
        for href in ("/about/", "/editorial-policy/", "/terms/", "/advertising/", "/corrections/", "/contact/"):
            self.assertIn(f'href="{href}"', foot)
        self.assertIn('placeholder="Search 2 servers"', foot)

    def test_terminal_dim_uses_the_token_not_light_ink3(self):
        css = (ROOT / "style.css").read_text()
        self.assertIn(".termhead .mono.dim", css)
        self.assertIn("color:var(--termdim)", css)
        self.assertIn(".tabs>button{flex:none", css)
        self.assertIn("table.ai-table{width:100%;table-layout:fixed}", css)


class UnportedBodies(unittest.TestCase):
    def test_about_privacy_and_404(self):
        pages = dict((slug, text) for slug, _url, text in trust_pages.build(_data(), 30, 120, 40))
        about = pages["about"]
        self.assertIn("<h1>A plain index of the official MCP registry</h1>", about)
        self.assertIn(">About</span>", about)
        self.assertIn("What we do", about)
        self.assertIn("Records read per snapshot", about)
        self.assertIn("By the Kymata Labs editorial team", about)
        self.assertEqual(about.count("<h1>"), 1)
        page = hubs.not_found()
        self.assertIn("<h1>That page isn't in the index</h1>", page)
        self.assertIn('name="robots" content="noindex"', page)
        self.assertNotIn('aria-current="page"', page)
        self.assertIn('type="search"', page)
        with tempfile.TemporaryDirectory() as d:
            ai_page.write(d, _data(), [], 30, 120, 40)
            privacy = (pathlib.Path(d) / "privacy" / "index.html").read_text()
            legacy = (pathlib.Path(d) / "privacy.html").read_text()
        self.assertIn("<h1>Privacy</h1>", privacy)
        self.assertIn(">Summary</div>", privacy)
        self.assertIn("What we store", privacy)
        self.assertIn('href="https://getmcpindex.com/privacy/"', privacy)
        self.assertIn("<h1>Privacy</h1>", legacy)

    def test_guides_howto_and_article(self):
        data = _data()
        with tempfile.TemporaryDirectory() as d:
            guides.write(d, data)
            root = pathlib.Path(d)
            index = (root / "guides" / "index.html").read_text()
            howto = (root / "guides" / "add-mcp-server-to-claude-code" / "index.html").read_text()
            article = (root / "guides" / "what-is-an-mcp-server" / "index.html").read_text()
        self.assertIn("<h1>Add any MCP server to <em>your</em> AI app</h1>", index)
        self.assertIn("By AI app", index)
        self.assertIn('class="card"', index)
        self.assertIn(">Short answer</div>", howto)
        self.assertIn("on 2026-12-01", howto)
        self.assertIn("Dec 1, 2026", howto)
        self.assertIn('class="step"', howto)
        self.assertNotIn("cLaude", howto)
        self.assertIn(">In one sentence</div>", article)
        self.assertIn('class="toc"', article)
        self.assertEqual(article.count("<h1>"), 1)

    def test_ai_stats_best_claude_and_topic(self):
        data = _data()
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "llms.txt").write_text("# getmcpindex\n> Searchable index of the official MCP registry.\n")
            (root / "llms-full.txt").write_text("# getmcpindex: full\n## Playwright MCP\n")
            (root / "guides").mkdir()
            (root / "servers").mkdir()
            ai_page.write(d, data, [], 30, 120, 40)
            hubs.write_stats(d, data)
            hubs.write_topics(d, data)
            intent_pages.write(d, data)
            pg = []
            for i in range(5):
                pg.append({
                    "name": f"io.github.example/pg-{i}", "title": f"PostgreSQL {i}", "slug": f"pg-{i}",
                    "description": "Query PostgreSQL databases with read-only SQL", "category": "Databases",
                    "transport": "Local", "updated_at": "2026-12-01T00:00:00Z", "npm_weekly": 10 + i,
                })
            hubs.write_topics(root, {"generated_date": "2026-12-04", "servers": pg, "extended": []})
            ai = (root / "ai" / "index.html").read_text()
            stats = (root / "stats" / "index.html").read_text()
            best = (root / "best-mcp-servers" / "index.html").read_text()
            claude = (root / "claude-code" / "index.html").read_text()
            topic = (root / "servers" / "postgres" / "index.html").read_text()
        self.assertIn("<h1>Machine-readable getmcpindex</h1>", ai)
        self.assertIn("/llms.txt", ai)
        self.assertIn(">Copy</", ai)
        self.assertRegex(ai, r'<span class="tp-n">01</span><h2 class="d-h">Core purpose &amp; identity')
        self.assertIn('class="ai-table-wrap"', ai)
        self.assertIn("<em>2 alive</em>", stats)
        self.assertIn("Dec 4 at 3:00 UTC", stats)
        self.assertNotIn(">2026-12-04T03:00:36", stats)
        self.assertIn("As of 2026-12-04, the official MCP registry holds", stats)
        self.assertIn("<em>ranked by real installs</em>", best)
        self.assertIn("npm / week", best)
        self.assertNotRegex(best, r"\dnpm")
        self.assertIn("AI apps", claude)
        self.assertIn('class="copy"', claude)
        self.assertIn(">Copy</", claude)
        self.assertIn("Product hub", topic)
        self.assertIn(">Quick answer</div>", topic)
        self.assertNotRegex(topic, r"30 days\d")

    def test_server_detail_shows_stars_and_forks_once(self):
        data = _data()
        build_data.mark_index_tier(data["servers"])
        pages = {}
        build_data.generate_details(data, page_sink=lambda slug, body: pages.__setitem__(slug, body.decode()))
        page = pages["io-github-microsoft-playwright-mcp"]
        self.assertEqual(page.count('<div class="k">GitHub stars</div>'), 1)
        self.assertEqual(page.count('<div class="k">Forks</div>'), 1)
        strip = page[page.index('id="popularity"'):]
        strip = strip[:strip.index("</div>")]
        for dup in ("GitHub stars", "forks", "Last commit", "npm downloads / week"):
            self.assertNotIn(dup, strip)
        self.assertNotIn("License", strip)
        self.assertNotIn("Apache-2.0", strip)
        self.assertIn("Apache-2.0", page)  # the license still shows in Trust & access
        self.assertIn("GitHub data fetched", page)

    def test_server_detail_sidebar_tabs_and_icons(self):
        data = _data()
        build_data.mark_index_tier(data["servers"])
        pages = {}
        build_data.generate_details(data, page_sink=lambda slug, body: pages.__setitem__(slug, body.decode()))
        page = pages["io-github-microsoft-playwright-mcp"]
        self.assertIn("Trust &amp; access", page)
        self.assertIn(">Momentum</b>", page)
        self.assertIn(">Alternatives</b>", page)
        self.assertIn("Forks", page)
        self.assertIn("Last commit", page)
        self.assertIn("Official ·", page)
        self.assertIn("No auth", page)
        self.assertIn(">Copy</", page)
        self.assertIn('class="tabs tw"', page)
        self.assertIn("Claude Desktop", page)
        self.assertIn("Dec 1, 2026", page)
        self.assertIn("GitHub read Dec 2 · npm 7 days to Dec 2 · registry updated Nov 18.", page)
        self.assertIn("GitHub data fetched Dec 2, 2026", page)
        self.assertNotIn(">copy</button>", page)


class WorkflowAndModel(unittest.TestCase):
    def test_update_workflow_keeps_the_primary_cron_and_adds_the_gated_fallback(self):
        wf = (ROOT / ".github/workflows/update.yml").read_text()
        self.assertIn('- cron: "32 9 * * *"', wf)
        self.assertIn('- cron: "47 18 * * *"', wf)
        self.assertIn("should-refresh", wf)
        self.assertIn('needs.should-refresh.outputs.go', wf)
        self.assertIn("captured_at", wf)
        self.assertIn("hour=9, minute=32", wf)
        for step in ("python -m unittest discover -s tests", "node --test tests/*.test.mjs",
                     "registry_collect.py", "signals.py", "release_pipeline.py build", "publish_release.py",
                     "indexnow_release.py", "upload-artifact@v4"):
            self.assertIn(step, wf)


if __name__ == "__main__":
    unittest.main()
