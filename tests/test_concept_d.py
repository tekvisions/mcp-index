"""Concept D theme, high-intent pages, sitemap index, and machine-readable freshness."""
import json
import pathlib
import re
import tempfile
import unittest

import ai_page
import intent_pages
import shell
import sitemap_pages

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Theme(unittest.TestCase):
    def test_dual_theme_tokens_and_no_flash_script(self):
        css = (ROOT / "style.css").read_text()
        for token in ("#0D0C0B", "#FF6B2C", "#34D399", "#A5B4FC", "#FAFAF8", "#B83A0B", "#F95A1F", "#047857"):
            self.assertIn(token, css)
        self.assertIn(':root[data-theme="light"]', css)
        head = shell.head()
        self.assertIn('localStorage.getItem("theme")', head)
        self.assertIn("prefers-color-scheme: light", head)
        header = shell.header()
        self.assertIn('data-theme-value="dark"', header)
        self.assertIn('data-theme-value="light"', header)
        self.assertIn('aria-label="Dark theme"', header)
        self.assertIn('aria-label="Light theme"', header)

    def test_positioning_is_in_the_home_template_and_llms(self):
        home = (ROOT / "index.source.html").read_text()
        title = re.search(r"<title>(.*?)</title>", home).group(1)
        desc = re.search(r'<meta name="description" content="([^"]*)"', home).group(1)
        self.assertLessEqual(len(title), 60, title)
        self.assertTrue(120 <= len(desc) <= 160, (len(desc), desc))
        self.assertIn("searchable", title.lower())
        self.assertIn("official", home.lower())
        self.assertIn("the searchable official MCP registry", (ROOT / "llms.txt").read_text())
        self.assertIn("35,406", (ROOT / "llms.txt").read_text())
        self.assertIn("/api/search", (ROOT / "llms.txt").read_text())
        self.assertIn("/best-mcp-servers/", (ROOT / "llms.txt").read_text())
        self.assertNotIn("2239", (ROOT / "llms.txt").read_text())
        full = (ROOT / "llms-full.txt").read_text()
        self.assertIn("35,406", full)
        self.assertIn("/claude-code/", full)
        self.assertFalse((ROOT / "p.html").exists())


class Intent(unittest.TestCase):
    def test_best_and_ai_hubs_are_citable_pages(self):
        data = {"generated_date": "2026-12-03", "servers": [
            {"slug": "io-github-microsoft-playwright-mcp", "name": "io.github.microsoft/playwright-mcp", "title": "Playwright MCP",
             "description": "Playwright Tools for MCP", "category": "Browser Automation", "transport": "Local", "npm_weekly": 100,
             "packages": [{"registryType": "npm", "identifier": "@playwright/mcp", "transport": {"type": "stdio"}}]},
        ], "extended": []}
        with tempfile.TemporaryDirectory() as d:
            urls = intent_pages.write(d, data)
            self.assertEqual(
                [u.split(".com")[1] for u, _ in urls],
                ["/best-mcp-servers/", "/claude-code/", "/cursor/", "/codex/", "/chatgpt/", "/gemini/"],
            )
            for url, _day in urls:
                rel = url.split(".com")[1]
                text = (pathlib.Path(d) / rel.strip("/") / "index.html").read_text()
                title = re.search(r"<title>(.*?)</title>", text).group(1)
                desc = re.search(r'<meta name="description" content="([^"]*)"', text).group(1)
                self.assertLessEqual(len(title), 60, title)
                self.assertTrue(120 <= len(desc) <= 160, (rel, len(desc), desc))
                self.assertIn('rel="canonical"', text)
                self.assertIn('"FAQPage"', text)
                self.assertIn('"BreadcrumbList"', text)
                self.assertEqual(text.count("<h1>"), 1)
            best = (pathlib.Path(d) / "best-mcp-servers" / "index.html").read_text()
            self.assertIn("100", best)
            self.assertIn("npm / week", best)
            self.assertNotIn("quality score", best.lower())


class Sitemap(unittest.TestCase):
    def test_demand_order_and_index_past_the_chunk(self):
        rows = [
            {"slug": "zzz", "name": "com.example/zzz", "title": "Zed", "npm_weekly": 5},
            {"slug": "playwright", "name": "io.github.microsoft/playwright-mcp", "title": "Playwright", "npm_weekly": 9},
            {"slug": "other", "name": "com.example/other", "title": "Other", "npm_weekly": 50},
        ]
        urls = [("https://getmcpindex.com/", "2026-12-03")] + [
            (f"https://getmcpindex.com/s/{r['slug']}", "2026-12-03") for r in rows]
        ordered = sitemap_pages.prioritize(urls, rows)
        self.assertEqual(ordered[0][0], "https://getmcpindex.com/")
        self.assertEqual(ordered[1][0], "https://getmcpindex.com/s/playwright")
        self.assertLess(
            ordered.index(("https://getmcpindex.com/s/other", "2026-12-03")),
            ordered.index(("https://getmcpindex.com/s/zzz", "2026-12-03")),
        )
        with tempfile.TemporaryDirectory() as d:
            names = sitemap_pages.write(d, ordered, "2026-12-03", chunk=2)
            self.assertEqual(names, ["sitemap-1.xml", "sitemap-2.xml"])
            index = (pathlib.Path(d) / "sitemap.xml").read_text()
            self.assertIn("<sitemapindex", index)
            self.assertIn("https://getmcpindex.com/sitemap-1.xml", index)
            first = (pathlib.Path(d) / "sitemap-1.xml").read_text()
            self.assertLess(first.index("/s/playwright"), first.index("/s/other") if "/s/other" in first else 10**9)


class Machine(unittest.TestCase):
    def test_openapi_documents_the_search_and_glm_routes(self):
        with tempfile.TemporaryDirectory() as d:
            ai_page._openapi(pathlib.Path(d), "2026-12-03")
            text = (pathlib.Path(d) / "openapi.yaml").read_text()
            for path in ("/api/search", "/api/ai/stack", "/api/ai/config"):
                self.assertIn(path, text)
            llms = (ROOT / "llms.txt").read_text()
            self.assertIn("FIREWORKS_API_KEY", llms)
            self.assertIn("accounts/fireworks/routers/glm-5p3-flash-us", llms)
            self.assertIn("https://us.api.fireworks.ai/inference/v1", text)
            self.assertNotIn("ZAI_API_KEY", llms)
            self.assertNotIn("ZAI_API_KEY", text)


if __name__ == "__main__":
    unittest.main()
