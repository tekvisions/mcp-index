"""Publisher-confirmed listing rename for io.github.figranium/figranium-mcp.

Aser Nasr (Figranium) asked on 2026-12-30 to show the product as
"Figranium Browsers MCP", keep Figranium as the publisher, keep the official
registry identifier and URL slug, and use https://figranium.dev as the homepage.
The official registry still publishes older titles ("Figranium MCP", "Figranium")
and earlier versions omit websiteUrl, so the release pipeline must apply a
durable override keyed by registry name on every rebuild.
"""
import datetime
import html
import json
import pathlib
import re
import tempfile
import unittest

import hubs
import release_pipeline
import trust_pages
from build_data import assign_slugs, display_name, generate_details, mark_index_tier

NAME = "io.github.figranium/figranium-mcp"
SLUG = "io-github-figranium-figranium-mcp"
OLD_TITLE = "Figranium MCP"
NEW_TITLE = "Figranium Browsers MCP"
HOMEPAGE = "https://figranium.dev"
DESC = "MCP server for creating, running, inspecting, and scheduling Figranium browser automations."
NOW = datetime.datetime(2026, 12, 30, 18, 0, tzinfo=datetime.timezone.utc)
META = {"status": "active", "updatedAt": "2026-10-10T11:21:34Z", "publishedAt": "2026-10-10T11:21:34Z"}
PACKAGE = {"registryType": "npm", "identifier": "figranium-mcp", "version": "1.4.0",
           "transport": {"type": "stdio"}}
INDEX_SIGNALS = {
    "npm_weekly": 172,
    "npm_fetched": "2026-12-25",
    "github": {"stars": 7, "forks": 1, "pushed_at": "2026-12-22T00:00:00Z",
               "license": "Apache-2.0", "fetched": "2026-12-23"},
}


def record(**kw):
    base = {"name": NAME, "title": OLD_TITLE, "description": DESC, "version": "1.4.0",
            "packages": [PACKAGE],
            "repository": {"url": "https://github.com/figranium/figranium-mcp.git", "source": "github"}}
    base.update(kw)
    return base


def catalog_row(server=None, meta=None):
    row = release_pipeline.make_row(server or record(), meta or META, NOW)
    row.update(INDEX_SIGNALS)
    return row


def built_page(row):
    mark_index_tier([row])
    with tempfile.TemporaryDirectory() as tmp:
        generate_details({"servers": [row], "generated_date": "2026-12-30"}, tmp, set())
        path = pathlib.Path(tmp) / "s" / SLUG / "index.html"
        return path.read_text()


def tag(page, pattern):
    match = re.search(pattern, page, flags=re.I | re.S)
    return html.unescape(match.group(1)) if match else ""


class FigraniumListingRename(unittest.TestCase):
    def test_release_row_uses_the_publisher_product_name_and_homepage(self):
        row = catalog_row()
        self.assertEqual(row["name"], NAME)
        self.assertEqual(row["title"], NEW_TITLE)
        self.assertEqual(row["website"], HOMEPAGE)
        self.assertEqual(assign_slugs([dict(row)])[0]["slug"], SLUG)
        self.assertEqual(display_name(row["title"], row["name"]), NEW_TITLE)

    def test_latest_registry_title_figranium_still_becomes_the_product_name(self):
        latest = record(title="Figranium", version="2.0.0", websiteUrl=HOMEPAGE,
                        description="Visual browser automation MCP server: turn browser workflows into reusable Tasks for AI agents.",
                        packages=[{"registryType": "npm", "identifier": "figranium-mcp", "version": "2.0.0",
                                   "transport": {"type": "stdio"}}])
        meta = {"status": "active", "updatedAt": "2026-12-29T06:09:37Z", "publishedAt": "2026-12-29T06:09:37Z"}
        row = catalog_row(latest, meta)
        self.assertEqual(row["title"], NEW_TITLE)
        self.assertEqual(row["website"], HOMEPAGE)
        self.assertEqual(row["name"], NAME)

    def test_built_page_shows_the_new_name_and_keeps_identity_fields(self):
        row = catalog_row()
        row["slug"] = SLUG
        page = built_page(row)

        self.assertEqual(tag(page, r"<h1>(.*?)</h1>"), NEW_TITLE)
        title = tag(page, r"<title>(.*?)</title>")
        self.assertIn(NEW_TITLE, title)
        self.assertNotIn(OLD_TITLE, title)

        meta_desc = tag(page, r'<meta name="description" content="(.*?)"')
        self.assertIn(NEW_TITLE, meta_desc)
        self.assertNotIn(OLD_TITLE, meta_desc)

        for attr in ('property="og:title"', 'property="og:description"',
                     'name="twitter:title"', 'name="twitter:description"'):
            value = tag(page, rf'<meta {attr} content="(.*?)"')
            self.assertIn(NEW_TITLE, value, attr)
            self.assertNotIn(OLD_TITLE, value, attr)

        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1))
        names = []
        for block in ld:
            if isinstance(block, dict) and block.get("name"):
                names.append(block["name"])
            if isinstance(block, dict) and block.get("@type") == "BreadcrumbList":
                names.extend(item.get("name") for item in block.get("itemListElement") or [])
        self.assertIn(NEW_TITLE, names)
        self.assertNotIn(OLD_TITLE, names)
        software = next(block for block in ld if isinstance(block, dict) and block.get("@type") == "SoftwareApplication")
        self.assertEqual(software["name"], NEW_TITLE)
        self.assertEqual(software["identifier"], NAME)
        self.assertEqual(software.get("sameAs"), [HOMEPAGE])

        self.assertIn(f'<link rel="canonical" href="https://getmcpindex.com/s/{SLUG}">', page)
        self.assertIn(f'<span class="slug">{NAME}</span>', page)
        self.assertIn(f"<dt>Publisher</dt><dd>figranium</dd>", page)
        self.assertIn("Official · Figranium namespace", page)
        self.assertNotIn("Figranium Browsers namespace", page)
        self.assertIn(f'href="{HOMEPAGE}"', page)
        self.assertNotIn(OLD_TITLE, page)

    def test_stale_catalog_row_still_renders_the_override(self):
        row = catalog_row()
        row["slug"] = SLUG
        row["title"] = OLD_TITLE
        row["website"] = None
        page = built_page(row)
        self.assertEqual(tag(page, r"<h1>(.*?)</h1>"), NEW_TITLE)
        self.assertIn(NEW_TITLE, tag(page, r"<title>(.*?)</title>"))
        self.assertIn(f'href="{HOMEPAGE}"', page)
        self.assertIn(f"<dt>Publisher</dt><dd>figranium</dd>", page)
        self.assertNotIn(OLD_TITLE, page)

    def test_llms_category_search_and_compare_use_the_same_name(self):
        row = catalog_row()
        row["slug"] = SLUG
        mark_index_tier([row])
        peer = {"name": "io.github.ChromeDevTools/chrome-devtools-mcp", "title": "Chrome DevTools MCP",
                "slug": "io-github-chromedevtools-chrome-devtools-mcp",
                "description": "MCP server for Chrome DevTools", "category": row["category"],
                "transport": "Local", "updated_at": "2026-12-20T00:00:00Z",
                "published_at": "2026-12-01T00:00:00Z", "npm_weekly": 2000,
                "registries": ["npm"], "pkg_ids": {"npm": "chrome-devtools-mcp"},
                "packages": [{"registryType": "npm", "identifier": "chrome-devtools-mcp",
                              "transport": {"type": "stdio"}}]}
        mark_index_tier([row, peer])

        data = {"generated_date": "2026-12-30", "generated_at": "2026-12-30T18:00:00+00:00",
                "server_count": 2, "registry_records": 2, "deleted_count": 0, "deprecated_count": 0,
                "outside_window_count": 0, "new_this_week": 0,
                "category_counts": {row["category"]: 2}, "servers": [row, peer], "extended": []}
        with tempfile.TemporaryDirectory() as tmp:
            release_pipeline.write_llms(pathlib.Path(tmp), data)
            llms_full = (pathlib.Path(tmp) / "llms-full.txt").read_text()
        self.assertIn(f"[{NEW_TITLE}]", llms_full)
        self.assertIn(NAME, llms_full)
        self.assertNotIn(OLD_TITLE, llms_full)

        self.assertIn(f"<h3>{NEW_TITLE}</h3>", hubs.row(row))
        self.assertNotIn(OLD_TITLE, hubs.row(row))

        slim_title = row["title"]
        self.assertEqual(slim_title, NEW_TITLE)

        with tempfile.TemporaryDirectory() as tmp:
            generate_details({"servers": [peer, row], "generated_date": "2026-12-30"}, tmp, set())
            peer_page = (pathlib.Path(tmp) / "s" / peer["slug"] / "index.html").read_text()
            category = pathlib.Path(tmp)
            hubs.write(category, data)
            cat_page = (category / "category" / "browser-automation" / "index.html").read_text()
        self.assertIn(NEW_TITLE, cat_page)
        self.assertNotIn(OLD_TITLE, cat_page)
        if 'id="alternatives"' in peer_page:
            self.assertIn(NEW_TITLE, peer_page)
            self.assertNotIn(OLD_TITLE, peer_page)

    def test_other_listings_keep_their_registry_titles(self):
        other = release_pipeline.make_row({
            "name": "io.github.acme/browser-mcp", "title": "Browser MCP",
            "description": "Drive a local browser from an agent.",
            "version": "1.0.0",
            "packages": [{"registryType": "npm", "identifier": "browser-mcp", "transport": {"type": "stdio"}}],
        }, META, NOW)
        self.assertEqual(other["title"], "Browser MCP")
        self.assertIsNone(other.get("website"))

    def test_corrections_log_records_the_rename(self):
        self.assertTrue(any(
            d == "2026-12-30" and "Renamed Figranium MCP to Figranium Browsers MCP at the publisher's request." in (what + " " + changed)
            for d, what, changed in trust_pages.CORRECTIONS
        ))


if __name__ == "__main__":
    unittest.main()
