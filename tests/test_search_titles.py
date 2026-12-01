import collections, html, json, pathlib, re, tempfile, unittest
import hubs
from build_data import seo_title, display_name, categorize, category_text


class LeafTitles(unittest.TestCase):
    def test_researched_pattern_and_readable_names(self):
        self.assertEqual(seo_title('Playwright', 'io.github.microsoft/playwright-mcp', False), 'Playwright MCP Server: Install & Config JSON | getmcpindex')
        self.assertEqual(display_name('playwright-mcp', 'io.github.microsoft/playwright-mcp'), 'Playwright MCP')
        self.assertEqual(seo_title('playwright-mcp', 'io.github.microsoft/playwright-mcp', False), 'Playwright MCP Server: Install & Config JSON | getmcpindex')
        self.assertEqual(display_name('mcp_aws_s3-server', 'x/y'), 'MCP AWS S3 Server')
        self.assertEqual(display_name('GitHub', 'io.github.github/github-mcp-server'), 'GitHub')
        # never "MCP Server MCP Server"
        t = seo_title('Postgres MCP Server', 'com.x/pg', False)
        self.assertEqual(t.lower().count('mcp server'), 1, t)

    def test_always_at_most_60_and_disambiguated(self):
        long = 'Levea — Autonomous AI Video Editor (37 Tools, 280+ Caption Templates, OAuth 2.1)'
        for title, name, dup in [(long, 'ai.levea/editor', True), (long, 'ai.levea/editor-2', True), ('site', 'com.example/site', False), ('x' * 90, 'a/b', False)]:
            self.assertLessEqual(len(seo_title(title, name, dup)), 60)
        self.assertNotEqual(seo_title(long, 'ai.levea/editor', True), seo_title(long, 'ai.levea/editor-2', True))
        self.assertIn('com.example/site', seo_title('site', 'com.example/site', False))


    def test_generated_pages_have_unique_titles_after_humanizing(self):
        from build_data import generate_details
        servers = [{'name': 'a.one/playwright-mcp', 'title': 'playwright-mcp'}, {'name': 'b.two/x', 'title': 'Playwright MCP'},
                   {'name': 'c.three/site', 'title': 'site'}, {'name': 'd.four/site', 'title': 'site'}]
        seen = {}
        generate_details({'servers': servers}, None, set(), page_sink=lambda slug, body: seen.setdefault(slug, html.unescape(re.search('<title>(.*?)</title>', body.decode()).group(1))))
        self.assertEqual(len(set(seen.values())), 4, seen)

    def test_collision_winner_keeps_clean_title(self):
        from build_data import unique_titles
        servers = [{'name': 'io.github.someone/github', 'title': 'GitHub', 'published_at': '2025-01-01T00:00:00Z'},
                   {'name': 'io.github.github/github-mcp-server', 'title': 'GitHub', 'published_at': '2025-06-01T00:00:00Z'},
                   {'name': 'io.github.microsoft/playwright-mcp', 'title': 'playwright-mcp', 'published_at': '2025-12-01T00:00:00Z'},
                   {'name': 'io.github.other/pw', 'title': 'Playwright MCP', 'published_at': '2025-09-01T00:00:00Z'}]
        u = unique_titles(servers)
        self.assertEqual(u['io.github.github/github-mcp-server'], 'GitHub MCP Server: Install & Config JSON | getmcpindex')
        self.assertEqual(u['io.github.microsoft/playwright-mcp'], 'Playwright MCP Server: Install & Config JSON | getmcpindex')
        self.assertIn('io.github.someone/github', u['io.github.someone/github'])
        self.assertIn('io.github.other/pw', u['io.github.other/pw'])
        self.assertEqual(len({v.lower() for v in u.values()}), 4)

def srv(name, title, desc, transport='Remote'):
    return {'name': name, 'title': title, 'description': desc, 'transport': transport, 'updated_at': '2026-11-30T10:00:00Z',
            'published_at': '2026-11-30T10:00:00Z', 'registries': ['npm'],
            'slug': re.sub('[^a-z0-9]+', '-', name.lower()).strip('-'), 'category': categorize(category_text(title, desc, name))}


class HubTitles(unittest.TestCase):
    def data(self):
        rows = [srv(f'org.example/gh{i}', f'GH {i}', 'GitHub repository tools') for i in range(6)] + [srv('com.x/pg', 'PG', 'Query PostgreSQL with SQL', 'Local')]
        return {'generated_date': '2026-12-01', 'generated_at': '2026-12-01T05:00:00+00:00', 'server_count': len(rows), 'servers': rows, 'extended': [],
                'registry_records': 20, 'deleted_count': 1, 'deprecated_count': 1, 'outside_window_count': 11, 'new_this_week': 7,
                'category_counts': dict(collections.Counter(r['category'] for r in rows))}

    def titles(self, d):
        out = {}
        for p in pathlib.Path(d).rglob('index.html'):
            out[str(p.parent.relative_to(d))] = html.unescape(re.search('<title>(.*?)</title>', p.read_text()).group(1))
        return out

    def test_hub_titles_follow_search_strings(self):
        with tempfile.TemporaryDirectory() as d:
            data = self.data(); hubs.write(d, data); hubs.write_topics(d, data); hubs.write_stats(d, data)
            t = self.titles(d)
        self.assertEqual(t['servers/github'], 'GitHub MCP Server: URL, Setup & 6 Options | getmcpindex')
        self.assertEqual(t['category/code-git'], 'Code & Git MCP Servers 2026 (6) | getmcpindex')
        self.assertEqual(t['remote'], 'Remote MCP Servers: 6 Hosted URLs (2026) | getmcpindex')
        self.assertEqual(t['stats'], 'MCP Server Stats 2026: 7 Servers Tracked | getmcpindex')
        for k, v in t.items():
            self.assertLessEqual(len(v), 60, (k, v))
        self.assertEqual(len(set(t.values())), len(t))


if __name__ == '__main__':
    unittest.main()
