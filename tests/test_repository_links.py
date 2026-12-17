"""Server pages link a repository only when the registry record (or a publisher-confirmed
override) supplies one. The registry name's io.github.<user>/<name> namespace is never turned
into a URL: DarkGen Studio (io.github.agent-n41/studio-mcp) has no repository field, and the
page linked https://github.com/agent-n41/studio-mcp, which 404s (publisher report, 2026-12-17).
"""
import datetime, re, unittest
import build_data, release_pipeline
from build_data import generate_details

NOW = datetime.datetime(2026, 12, 17, 12, 0, tzinfo=datetime.timezone.utc)
META = {"status": "active", "updatedAt": "2026-12-14T10:00:00Z", "publishedAt": "2026-12-14T10:00:00Z"}
REMOTE = [{"type": "streamable-http", "url": "https://example.org/mcp"}]


def record(name, **kw):
    return dict({"name": name, "title": name.split("/")[-1], "description": "A hosted test server for repository link checks.",
                 "version": "1.0.0", "remotes": REMOTE}, **kw)


def page_for(row):
    seen = {}
    generate_details({"servers": [row]}, None, set(), page_sink=lambda slug, body: seen.setdefault(slug, body.decode()))
    return next(iter(seen.values()))


def github_hrefs(page):
    return sorted(set(re.findall(r'href="(https://github\.com/[^"]*)"', page)))


class NoSynthesizedRepository(unittest.TestCase):
    def test_github_namespace_without_repository_links_no_repo(self):
        row = release_pipeline.make_row(record("io.github.someone/some-tool", websiteUrl="https://example.org"), META, NOW)
        self.assertIsNone(row["repository"])
        page = page_for(row)
        self.assertEqual(github_hrefs(page), [])
        self.assertIn('href="https://example.org"', page)  # website still shows

    def test_registry_repository_is_linked(self):
        row = release_pipeline.make_row(record("io.github.someone/some-tool",
                                               repository={"url": "https://github.com/someone/real-repo", "source": "github"}), META, NOW)
        self.assertEqual(github_hrefs(page_for(row)), ["https://github.com/someone/real-repo"])


class PublisherRepositoryOverride(unittest.TestCase):
    def test_darkgen_studio_points_at_darkgen_mcp(self):
        row = release_pipeline.make_row(record("io.github.agent-n41/studio-mcp", title="DarkGen Studio",
                                               websiteUrl="https://darkgen.ai"), META, NOW)
        self.assertEqual(row["repository"], "https://github.com/agent-n41/darkgen-mcp")
        page = page_for(row)
        self.assertIn("https://github.com/agent-n41/darkgen-mcp", github_hrefs(page))
        self.assertNotIn("github.com/agent-n41/studio-mcp", page)

    def test_legacy_builder_applies_the_same_override(self):
        self.assertEqual(build_data.repository_for("io.github.agent-n41/studio-mcp", None), "https://github.com/agent-n41/darkgen-mcp")
        self.assertIsNone(build_data.repository_for("io.github.someone/x", None))
        self.assertEqual(build_data.repository_for("a/b", {"url": "https://gitlab.com/a/b"}), "https://gitlab.com/a/b")


if __name__ == "__main__":
    unittest.main()
