"""Publisher-confirmed listing corrections for io.github.jakcmencz/sentinel-ir-mcp.

Jakub (@jakcmencz) asked for three factual updates (2026-12-20):
- category Files & Storage -> Security (the keyword rule matched "files")
- install note Node 18+ -> Node 20+ (package.json engines.node is >=20)
- tool list, read-only annotations, and OpenSSF OSPS Baseline Level 1 links
"""
import datetime
import pathlib
import tempfile
import unittest

import release_pipeline
from build_data import categorize, category_text, generate_details

NAME = "io.github.jakcmencz/sentinel-ir-mcp"
SLUG = "io-github-jakcmencz-sentinel-ir-mcp"
TITLE = "Sentinel-IR"
DESC = "Structural IR of JS/TS/Python/Rust files for AI agents: risk and signals instead of raw source."
NOW = datetime.datetime(2026, 12, 20, 12, 0, tzinfo=datetime.timezone.utc)
META = {"status": "active", "updatedAt": "2026-12-13T00:00:00Z", "publishedAt": "2026-12-13T00:00:00Z"}
PACKAGE = {"registryType": "npm", "identifier": "sentinel-ir-mcp", "version": "0.5.26",
           "transport": {"type": "stdio"}}


def record(**kw):
    return dict({"name": NAME, "title": TITLE, "description": DESC, "version": "0.5.26",
                 "packages": [PACKAGE],
                 "repository": {"url": "https://github.com/jakcmencz/sentinel-ir-mcp", "source": "github"}}, **kw)


def built_page(row):
    with tempfile.TemporaryDirectory() as tmp:
        generate_details({"servers": [row], "generated_date": "2026-12-20"}, tmp, set())
        path = pathlib.Path(tmp) / "s" / SLUG / "index.html"
        return path.read_text()


class SentinelIrListing(unittest.TestCase):
    def test_keyword_classifier_alone_files_sentinel_under_files_and_storage(self):
        self.assertEqual(categorize(category_text(TITLE, DESC, NAME)), "Files & Storage")

    def test_release_row_uses_security_and_confirmed_metadata(self):
        row = release_pipeline.make_row(record(), META, NOW)
        self.assertEqual(row["category"], "Security")
        self.assertEqual([t["name"] for t in row["tools"]],
                         ["analyze_code", "analyze_file", "analyze_directory"])
        for tool in row["tools"]:
            self.assertEqual(tool["annotations"],
                             {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False})
        urls = [c["url"] for c in row["certifications"]]
        self.assertEqual(urls, [
            "https://www.bestpractices.dev/projects/18427?criteria_level=baseline-1",
            "https://www.bestpractices.dev/projects/18428?criteria_level=baseline-1",
        ])

    def test_built_page_renders_the_three_requested_corrections(self):
        row = release_pipeline.make_row(record(), META, NOW)
        row["slug"] = SLUG
        page = built_page(row)
        self.assertIn("/category/security/", page)
        self.assertIn("Indexed under <b>Security</b>", page)
        self.assertIn("<dt>Category</dt><dd>Security</dd>", page)
        self.assertNotIn("Indexed under <b>Files &amp; Storage</b>", page)
        self.assertNotIn("<dt>Category</dt><dd>Files &amp; Storage</dd>", page)

        self.assertIn("Needs Node 20+.", page)
        self.assertNotIn("Node 18", page)

        self.assertNotIn("The registry record does not include a tool, prompt, or resource list.", page)
        for tool in ("analyze_code", "analyze_file", "analyze_directory"):
            self.assertIn(f"<b>{tool}</b>", page)
        self.assertIn("readOnlyHint: true, destructiveHint: false, openWorldHint: false", page)
        self.assertIn("Read-only", page)
        self.assertIn("do not modify the analysed project", page)
        self.assertIn("Optional audit logging can still write call records to a local file.", page)
        self.assertIn("OpenSSF OSPS Baseline Level 1", page)
        self.assertIn("https://www.bestpractices.dev/projects/18427?criteria_level=baseline-1", page)
        self.assertIn("https://www.bestpractices.dev/projects/18428?criteria_level=baseline-1", page)
        self.assertIn("<dt>OpenSSF</dt>", page)
        self.assertIn("OSPS Baseline Level 1 · ", page)
        self.assertIn(">Core engine</a>", page)
        self.assertIn(">MCP server</a>", page)
        self.assertIn("100% Met", page)

    def test_stale_row_still_renders_overrides_on_the_built_page(self):
        row = release_pipeline.make_row(record(), META, NOW)
        row["slug"] = SLUG
        row["category"] = "Files & Storage"
        row.pop("tools", None)
        row.pop("certifications", None)
        page = built_page(row)
        self.assertIn("Indexed under <b>Security</b>", page)
        self.assertIn("<b>analyze_code</b>", page)
        self.assertIn("https://www.bestpractices.dev/projects/18428?criteria_level=baseline-1", page)

    def test_other_npx_listings_keep_the_generic_node_note_and_missing_tool_copy(self):
        other = release_pipeline.make_row({
            "name": "io.github.acme/files-mcp", "title": "Files MCP",
            "description": "Read local files from a workspace folder.",
            "version": "1.0.0",
            "packages": [{"registryType": "npm", "identifier": "files-mcp", "transport": {"type": "stdio"}}],
        }, META, NOW)
        self.assertEqual(other["category"], "Files & Storage")
        self.assertNotIn("tools", other)
        with tempfile.TemporaryDirectory() as tmp:
            generate_details({"servers": [other], "generated_date": "2026-12-20"}, tmp, set())
            html = (pathlib.Path(tmp) / "s" / other["slug"] / "index.html").read_text()
        self.assertIn("Needs Node 18+.", html)
        self.assertIn("The registry record does not include a tool, prompt, or resource list.", html)
        self.assertNotIn("OpenSSF OSPS Baseline Level 1", html)
        self.assertNotIn("analyze_code", html)

    def test_brain_os_node_minimum_is_unchanged(self):
        from build_data import generate_details as gd
        server = {"name": "io.github.brainOS-HQ/brain-os", "title": "BrainOS", "transport": "Local",
                  "registries": ["npm"], "pkg_ids": {"npm": "brain-os"},
                  "packages": [{"registryType": "npm", "identifier": "brain-os", "version": "0.12.0",
                                "transport": {"type": "stdio"},
                                "packageArguments": [{"type": "positional", "value": "serve"}]}]}
        seen = {}
        gd({"servers": [server]}, None, set(), page_sink=lambda slug, body: seen.setdefault(slug, body.decode()))
        page = next(iter(seen.values()))
        self.assertIn("Needs Node 20+.", page)
        self.assertNotIn("Node 18", page)


if __name__ == "__main__":
    unittest.main()
