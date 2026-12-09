import html, json, pathlib, re, tempfile, unittest
import hubs
from build_data import categorize, category_text, seo_title


def srv(name, title, desc, transport='Remote', updated='2026-11-30T10:00:00Z'):
    return {'name': name, 'title': title, 'description': desc, 'transport': transport, 'updated_at': updated,
            'slug': re.sub('[^a-z0-9]+', '-', name.lower()).strip('-'), 'category': categorize(category_text(title, desc, name))}


class Taxonomy(unittest.TestCase):
    def test_namespace_and_substrings_no_longer_decide_category(self):
        self.assertEqual(categorize(category_text('Kling', 'Kling AI video generation for MCP hosts', 'io.github.mindstone/mcp-server-kling')), 'Media & Content')
        self.assertEqual(categorize(category_text('Guide', 'Provides a side panel guide', 'io.github.acme/guide')), 'Other')
        self.assertEqual(categorize(category_text('PG', 'Query PostgreSQL with read-only SQL', 'com.example/pg')), 'Databases')
        self.assertEqual(categorize(category_text('GitHub', 'Manage GitHub issues and pull requests', 'io.github.github/github-mcp-server')), 'Code & Git')


class Hubs(unittest.TestCase):
    def test_category_pages_are_dated_indexable_and_escape_publisher_text(self):
        data = {'generated_date': '2026-12-01', 'server_count': 3, 'servers': [
            srv('com.example/pg', 'PG <script>', 'Query PostgreSQL with read-only SQL'),
            srv('org.example/mysql', 'My', 'MySQL database access', 'Local'),
            srv('org.example/vague', 'Vague', 'Does things')],
            'extended': [srv('org.example/old-pg', 'Old PG', 'Postgres schema explorer for SQL databases', 'Local', '2026-10-01T00:00:00Z')]}
        with tempfile.TemporaryDirectory() as d:
            urls = hubs.write(d, data)
            self.assertEqual({u for u, _ in urls}, {'https://getmcpindex.com/categories/', 'https://getmcpindex.com/category/databases/'})
            page = (pathlib.Path(d) / 'category/databases/index.html').read_text()
            self.assertIn('PG &lt;script&gt;', page); self.assertNotIn('PG <script>', page)
            self.assertIn('As of 2026-12-01, the official MCP registry lists 2 active Databases MCP servers', page)
            self.assertIn('1 remote (hosted) and 1 local (stdio)', page)
            self.assertIn('/s/org-example-old-pg', page)
            self.assertNotIn('noindex', page)
            title = html.unescape(re.search('<title>(.*?)</title>', page).group(1))
            descr = html.unescape(re.search('name="description" content="(.*?)"', page).group(1))
            self.assertLessEqual(len(title), 60); self.assertTrue(120 <= len(descr) <= 160, descr)
            graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1))
            self.assertEqual([x['@type'] for x in graph], ['BreadcrumbList', 'ItemList'])
            self.assertFalse((pathlib.Path(d) / 'category/other').exists())


    def test_category_pages_mark_categories_in_nav_and_describe_the_real_order(self):
        used = dict(srv('com.example/pg', 'PG', 'Query PostgreSQL with read-only SQL', 'Local'), npm_weekly=500)
        data = {'generated_date': '2026-12-01', 'server_count': 2, 'servers': [used, srv('org.example/mysql', 'My', 'MySQL database access')], 'extended': []}
        with tempfile.TemporaryDirectory() as d:
            hubs.write(d, data)
            page = (pathlib.Path(d) / 'category/databases/index.html').read_text()
            self.assertIn('<a href="/categories/" aria-current="page" class="on">Categories</a>', page)
            self.assertIn('id="most-used"', page)
            intro = re.search(r'<p class="d-desc">(.*?)</p>', page).group(1)
            self.assertIn('most used this week first', intro)
            self.assertNotIn('servers are listed newest registry update first', intro)

    def test_not_found_matches_show_readable_names_not_slugs(self):
        hit = {'title': 'playwright-mcp', 'name': 'io.github.microsoft/playwright-mcp', 'slug': 'io-github-microsoft-playwright-mcp',
               'description': 'Playwright Tools for MCP', 'transport': 'Local', 'updated': '2026-11-18'}
        page = hubs.not_found({'generated_date': '2026-12-01', 'servers': [], 'not_found_hits': [hit]})
        self.assertIn('<b>Playwright MCP</b>', page)
        self.assertNotIn('<b>playwright-mcp</b>', page)

    def test_topic_pages_label_vendor_namespace_without_ranking_claims(self):
        rows = [srv('io.github.github/github-mcp-server', 'GitHub', 'Manage GitHub issues and pull requests'),
                srv('io.github.someone/gh-helper', 'GH helper', 'Search GitHub code', 'Local')] + \
               [srv(f'org.example/gh{i}', f'GH {i}', 'GitHub repository tools') for i in range(3)]
        data = {'generated_date': '2026-12-01', 'server_count': 5, 'servers': rows, 'extended': []}
        with tempfile.TemporaryDirectory() as d:
            urls = {u for u, _ in hubs.write_topics(d, data)}
            self.assertIn('https://getmcpindex.com/servers/github/', urls)
            self.assertNotIn('https://getmcpindex.com/servers/figma/', urls)
            page = (pathlib.Path(d) / 'servers/github/index.html').read_text()
            self.assertIn("Published under the vendor's own registry namespace", page)
            self.assertEqual(page.count('Vendor namespace</span>'), 1)
            # the FAQ may ask the searched question; answers state namespace facts and never call a server official
            self.assertIn('Is there an official GitHub MCP server?', page)
            self.assertIn("GitHub organization namespace, which the registry grants only to an owner of that organization", page)
            main = page.lower()
            main = main[main.index("<main"):main.index("</main>")]
            main = main.replace('official mcp registry', '').replace('official registry', '').replace('official model context protocol registry', '').replace('is there an official github mcp server?', '')
            self.assertNotRegex(main, r'\bbest\b|\btop \d|\bofficial\b')
            remote = (pathlib.Path(d) / 'remote/index.html').read_text()
            self.assertIn('As of 2026-12-01, 4 of the 5 listed servers', remote)

    def test_stats_page_and_json_agree_and_are_dated(self):
        rows = [srv('a/one', 'One', 'Query PostgreSQL', 'Remote'), srv('io.github.x/two', 'Two', 'Slack messages', 'Local')]
        for r in rows:
            r['registries'] = ['npm']; r['published_at'] = '2026-11-30T09:00:00Z'
        data = {'generated_date': '2026-12-01', 'generated_at': '2026-12-01T05:15:34+00:00', 'server_count': 2, 'servers': rows, 'extended': [],
                'registry_records': 10, 'deleted_count': 3, 'deprecated_count': 1, 'outside_window_count': 4, 'new_this_week': 2,
                'category_counts': {'Databases': 1, 'Communication': 1}}
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(hubs.write_stats(d, data), [('https://getmcpindex.com/stats/', '2026-12-01')])
            s = json.loads((pathlib.Path(d) / 'stats.json').read_text())
            self.assertEqual((s['registry_records'], s['active_updated_within_30_days'], s['listed_by_transport']), (10, 2, {'remote': 1, 'local': 1, 'unknown': 0}))
            page = (pathlib.Path(d) / 'stats/index.html').read_text()
            self.assertIn('As of 2026-12-01, the official MCP registry holds 10 latest-version server records. 2 (20.0%) are active', page)
            self.assertIn('"@type":"Dataset"', page)
            self.assertLessEqual(len(html.unescape(re.search('<title>(.*?)</title>', page).group(1))), 60)

    def test_stats_dataset_markup_has_license(self):
        # Search Console, Dec 8 2026: Dataset on /stats/ is missing the recommended "license" field.
        # The license must be an absolute URL to the site's own terms on reusing the data.
        rows = [srv('a/one', 'One', 'Query PostgreSQL', 'Remote')]
        data = {'generated_date': '2026-12-01', 'generated_at': '2026-12-01T05:15:34+00:00', 'server_count': 1, 'servers': rows, 'extended': [],
                'registry_records': 10, 'deleted_count': 3, 'deprecated_count': 1, 'outside_window_count': 4, 'new_this_week': 1,
                'category_counts': {'Databases': 1}}
        with tempfile.TemporaryDirectory() as d:
            hubs.write_stats(d, data)
            page = (pathlib.Path(d) / 'stats/index.html').read_text()
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
        nodes = [n for b in blocks for n in (b if isinstance(b, list) else b.get('@graph', [b]))]
        datasets = [n for n in nodes if n.get('@type') == 'Dataset']
        self.assertEqual(len(datasets), 1)
        for ds in datasets:
            self.assertEqual(ds.get('license'), 'https://getmcpindex.com/terms/#reuse')

if __name__ == '__main__':
    unittest.main()


class ProductHubSignals(unittest.TestCase):
    def test_owner_namespaces_and_shared_repo_stars(self):
        rows = [{"name": "io.github.github/github-mcp-server"}, {"name": "io.github.someone/github-tool"},
                {"name": "com.notion/mcp"}, {"name": "com.atlassian.mcp/rovo"}]
        self.assertEqual([(x["name"], k) for x, k in hubs.vendor_verified(rows, "github")], [("io.github.github/github-mcp-server", "github")])
        self.assertEqual([k for _, k in hubs.vendor_verified(rows, "atlassian")], ["domain"])
        mono = "https://github.com/modelcontextprotocol/servers"
        rows = [{"name": "a/git", "slug": "a", "repository": mono, "github": {"stars": 92000}, "npm_weekly": 10},
                {"name": "a/memory", "slug": "b", "repository": mono + ".git", "github": {"stars": 92000}},
                {"name": "c/solo", "slug": "c", "repository": "https://github.com/c/solo", "github": {"stars": 5}}]
        self.assertEqual([(x["name"], st, k) for x, st, k in hubs.most_starred(rows)], [("a/git", 92000, 2), ("c/solo", 5, 1)])
        self.assertEqual([x["name"] for x in hubs.most_downloaded(rows)], ["a/git"])


class HubInstall(unittest.TestCase):
    """A product hub must offer a working Install when client_setup can build the command, even if claude_code is missing."""

    def _pkg(self, ident):
        return {'registryType': 'npm', 'identifier': ident, 'transport': {'type': 'stdio'}}

    def _pg(self, i, weekly, ident=None):
        row = srv(f'io.github.acme/pg-tools-{i}', f'PG Tools {i}', 'Query PostgreSQL with read-only SQL', 'Local')
        row['npm_weekly'] = weekly
        if ident:
            row['packages'] = [self._pkg(ident)]
        return row

    def test_postgres_hub_falls_back_to_client_setup_when_claude_code_is_missing(self):
        rows = [self._pg(i, 1000 - i * 10, ident=f'@acme/pg-tools-{i}' if i < 2 else None) for i in range(5)]
        self.assertFalse(any(r.get('claude_code') for r in rows))
        data = {'generated_date': '2026-12-01', 'server_count': 5, 'servers': rows, 'extended': []}
        with tempfile.TemporaryDirectory() as d:
            hubs.write_topics(d, data)
            page = (pathlib.Path(d) / 'servers/postgres/index.html').read_text()
            self.assertIn('data-copy="claude mcp add --transport stdio pg-tools-0 -- npx -y @acme/pg-tools-0"', page)
            self.assertIn('data-copy="claude mcp add --transport stdio pg-tools-1 -- npx -y @acme/pg-tools-1"', page)
            self.assertGreaterEqual(page.count('>Install</button>'), 2)
            # the top two have packages, so those rows must not be inert slots
            self.assertEqual(page.count('cbtn-slot'), 0)

    def test_every_topic_hub_gets_an_install_when_client_setup_can_build_one(self):
        from build_data import client_setup, install_command
        topics = [
            ('io.github.github/github-mcp-server', 'GitHub', 'Manage GitHub issues and pull requests', '@acme/github-mcp', 900),
            ('io.github.acme/pg-tools', 'PG Tools', 'Query PostgreSQL with read-only SQL', '@acme/pg-tools', 800),
            ('io.github.microsoft/playwright-mcp', 'Playwright', 'Browser automation with Playwright', '@acme/playwright-mcp', 700),
        ]
        servers = []
        for i in range(5):
            for name, title, desc, ident, weekly in topics:
                r = srv(f'{name}-{i}' if i else name, f'{title} {i}' if i else title, desc, 'Local')
                r['npm_weekly'] = weekly - i
                r['packages'] = [{'registryType': 'npm', 'identifier': ident if i == 0 else f'{ident}-{i}', 'transport': {'type': 'stdio'}}]
                servers.append(r)
        data = {'generated_date': '2026-12-01', 'server_count': len(servers), 'servers': servers, 'extended': []}
        with tempfile.TemporaryDirectory() as d:
            hubs.write_topics(d, data)
            root = pathlib.Path(d) / 'servers'
            hubs_found = [p for p in root.glob('*/index.html') if p.parent.name != '']
            self.assertGreaterEqual(len(hubs_found), 3, [p.parent.name for p in hubs_found])
            missing = []
            for page_path in hubs_found:
                html = page_path.read_text()
                copies = set(re.findall(r'<button[^>]*data-copy="([^"]+)"[^>]*>', html))
                slugs = re.findall(r'<div class="rank">[\s\S]*?href="/s/([^"]+)"', html)
                # keep unique slugs in rank order (most-used list)
                seen, rank_slugs = set(), []
                for slug in slugs:
                    if slug not in seen:
                        seen.add(slug); rank_slugs.append(slug)
                for slug in rank_slugs:
                    row = next((x for x in servers if x['slug'] == slug), None)
                    if not row:
                        continue
                    cmd = install_command(row)
                    if cmd and hubs.esc(cmd) not in copies:
                        missing.append(f'{page_path.parent.name}:{slug}')
            self.assertEqual(missing, [])
