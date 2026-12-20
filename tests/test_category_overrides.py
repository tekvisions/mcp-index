"""Publisher-requested category corrections survive the daily registry re-sync.

Workgrade Benchmarks (org.workgrade/benchmarks) was filed under Security because the
fallback rule for Security matches the word "approvals" in its description
("...as approvals and instructions change"). Its maker asked for AI & Models
(Dec 14, 2026), so the release pipeline must apply an explicit override by
registry name on every rebuild.
"""
import datetime, unittest
import release_pipeline
from build_data import categorize, category_text, category_slug

WORKGRADE_DESC = "Look up AI model scores and grade 15 simulated work orders as approvals and instructions change."
NOW = datetime.datetime(2026, 12, 14, 3, 12, tzinfo=datetime.timezone.utc)
META = {"status": "active", "updatedAt": "2026-12-14T00:40:20Z", "publishedAt": "2026-12-14T00:40:20Z"}


def row(name, title, desc):
    return release_pipeline.make_row({"name": name, "title": title, "description": desc, "version": "1.0.0",
                                      "remotes": [{"type": "streamable-http", "url": "https://example.org/mcp"}]}, META, NOW)


class WorkgradeCategory(unittest.TestCase):
    def test_keyword_classifier_alone_files_workgrade_under_security(self):
        self.assertEqual(categorize(category_text("Workgrade Benchmarks", WORKGRADE_DESC, "org.workgrade/benchmarks")), "Security")

    def test_release_row_for_workgrade_is_ai_and_models(self):
        self.assertEqual(row("org.workgrade/benchmarks", "Workgrade Benchmarks", WORKGRADE_DESC)["category"], "AI & Models")

    def test_ai_and_models_is_an_existing_category_with_slug_ai_models(self):
        names = {n for n, _ in __import__("build_data").CATEGORY_RULES + __import__("build_data").FALLBACK_RULES}
        self.assertIn("AI & Models", names)
        self.assertEqual(category_slug("AI & Models"), "ai-models")

    def test_other_servers_keep_their_keyword_category(self):
        self.assertEqual(row("io.github.acme/pg", "PG", "Query PostgreSQL with read-only SQL")["category"], "Databases")
        self.assertEqual(row("com.variantgate/approvals", "VariantGate", "Human approval for AI agents: approvals before a risky action")["category"], "Security")


BIOLEADER_DESC = "Food packaging search, wholesale reference pricing, specifications, certificates and inquiry drafts."


class BioleaderCategory(unittest.TestCase):
    """Bioleader Procurement MCP (com.bioleaderpack/procurement) was filed under Legal & Government
    because that rule matches "procurement" in its title and registry name. Its publisher
    (Bioleader, biodegradable food packaging) asked for Commerce & Marketing (Dec 15, 2026)."""

    def test_keyword_classifier_alone_files_bioleader_under_legal_and_government(self):
        self.assertEqual(categorize(category_text("Bioleader Procurement", BIOLEADER_DESC, "com.bioleaderpack/procurement")), "Legal & Government")

    def test_release_row_for_bioleader_is_commerce_and_marketing(self):
        self.assertEqual(row("com.bioleaderpack/procurement", "Bioleader Procurement", BIOLEADER_DESC)["category"], "Commerce & Marketing")

    def test_commerce_and_marketing_is_an_existing_category_with_slug_commerce_marketing(self):
        import build_data
        names = {n for n, _ in build_data.CATEGORY_RULES + build_data.FALLBACK_RULES}
        self.assertIn("Commerce & Marketing", names)
        self.assertEqual(category_slug("Commerce & Marketing"), "commerce-marketing")

    def test_workgrade_override_still_applies(self):
        self.assertEqual(row("org.workgrade/benchmarks", "Workgrade Benchmarks", WORKGRADE_DESC)["category"], "AI & Models")

    def test_other_procurement_servers_keep_legal_and_government(self):
        self.assertEqual(row("io.github.acme/gov-procurement", "Gov Procurement", "Search government procurement tenders")["category"], "Legal & Government")


SENTINEL_DESC = "Structural IR of JS/TS/Python/Rust files for AI agents: risk and signals instead of raw source."


class SentinelIrCategory(unittest.TestCase):
    """Sentinel-IR MCP (io.github.jakcmencz/sentinel-ir-mcp) was filed under Files & Storage
    because that rule matches "files" in its description. Its maker asked for Security
    (Dec 20, 2026): a local static-analysis and security gate for AI coding agents."""

    def test_keyword_classifier_alone_files_sentinel_under_files_and_storage(self):
        self.assertEqual(categorize(category_text("Sentinel-IR", SENTINEL_DESC, "io.github.jakcmencz/sentinel-ir-mcp")), "Files & Storage")

    def test_release_row_for_sentinel_is_security(self):
        self.assertEqual(row("io.github.jakcmencz/sentinel-ir-mcp", "Sentinel-IR", SENTINEL_DESC)["category"], "Security")

    def test_security_is_an_existing_category_with_slug_security(self):
        import build_data
        names = {n for n, _ in build_data.CATEGORY_RULES + build_data.FALLBACK_RULES}
        self.assertIn("Security", names)
        self.assertEqual(category_slug("Security"), "security")

    def test_other_file_servers_keep_files_and_storage(self):
        self.assertEqual(row("io.github.acme/files-mcp", "Files MCP", "Read local files from a workspace folder")["category"], "Files & Storage")



if __name__ == "__main__":
    unittest.main()
