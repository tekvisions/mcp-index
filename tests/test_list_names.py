"""Pass 3: every list row shows the same readable name the server page uses, never a slug-shaped publisher title."""
import datetime, json, pathlib, re, tempfile, unittest

import build_data, hubs, release_pipeline
from render_catalog import render

ROOT = pathlib.Path(__file__).resolve().parents[1]
SLUGGY = {"name": "io.github.acme/playwright-mcp", "title": "playwright-mcp", "slug": "io-github-acme-playwright-mcp",
          "description": "Drive a browser", "category": "Browser Automation", "transport": "Local", "updated_at": "2026-12-01T00:00:00Z"}


class DisplayName(unittest.TestCase):
    def test_slug_titles_become_names_and_real_titles_and_domains_stay(self):
        self.assertEqual(build_data.display_name("playwright-mcp", "a/b"), "Playwright MCP")
        self.assertEqual(build_data.display_name("Context7", "a/b"), "Context7")
        self.assertEqual(build_data.display_name("ohmyho.st", "a/b"), "ohmyho.st")
        self.assertEqual(build_data.display_name("multi-dbs-mcp", "a/b"), "Multi Dbs MCP")


class Rows(unittest.TestCase):
    def test_home_and_catalog_rows_use_the_display_name(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            data = {"generated_at": "2026-12-01T05:00:00Z", "category_counts": {"Browser Automation": 1}, "top": [],
                    "servers": [dict(SLUGGY)] + [{"name": f"x/s{n}", "title": f"S{n}", "slug": f"x-s{n}", "updated_at": "2026-12-01"} for n in range(5)]}
            (p / "data.json").write_text(json.dumps(data))
            render(p, (ROOT / "index.source.html").read_text())
            home = (p / "index.html").read_text()
        self.assertIn("<h3>Playwright MCP</h3>", home)
        self.assertNotIn("<h3>playwright-mcp</h3>", home)

    def test_category_and_hub_rows_use_the_display_name(self):
        self.assertIn("<h3>Playwright MCP</h3>", hubs.row(SLUGGY))
        self.assertIn("<h3>Playwright MCP</h3>", hubs.used_row(dict(SLUGGY, npm_weekly=5)))
        data = {"generated_date": "2026-12-01", "server_count": 1, "servers": [SLUGGY]}
        with tempfile.TemporaryDirectory() as d:
            hubs.write(d, data)
            page = (pathlib.Path(d) / "category/browser-automation/index.html").read_text()
        self.assertIn("Playwright MCP", page)
        self.assertNotRegex(page, r"<h3>playwright-mcp</h3>")
        self.assertNotRegex(page, r'"name": ?"playwright-mcp"')

    def test_product_hub_rows_use_the_display_name(self):
        src = (ROOT / "hubs.py").read_text()
        raw = re.findall(r'esc\((?:[a-z]+(?:\[\d\])?)\.get\("title"\) or (?:[a-z]+(?:\[\d\])?)\.get\("name"\)(?: or "")?\)|esc\(x\.get\("title"\) or x\["name"\]\)', src)
        self.assertEqual(raw, [], "hubs.py still prints a raw publisher title")


class Source(unittest.TestCase):
    def test_published_rows_carry_the_display_title(self):
        now = datetime.datetime(2026, 12, 2, tzinfo=datetime.timezone.utc)
        row = release_pipeline.make_row({"name": "io.github.acme/playwright-mcp", "title": "playwright-mcp", "description": "x", "version": "1"},
                                        {"status": "active", "updatedAt": "2026-12-01T00:00:00Z", "publishedAt": "2026-11-01T00:00:00Z"}, now)
        self.assertEqual(row["title"], "Playwright MCP")


if __name__ == "__main__":
    unittest.main()
