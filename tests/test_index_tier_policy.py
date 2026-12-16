"""Index-tier policy: search engines are offered only the high-value server tier.

Every other listed server stays published and linked for visitors with
noindex,follow. The sitemap, llms-full.txt and the feeds list the same set.
Hubs, categories, guides and trust pages stay indexable.
"""
import contextlib, datetime, sys, gzip, io, json, pathlib, re, shutil, tempfile, unittest, zlib
from registry_collect import collect, OFFICIAL
from release_pipeline import build

SOURCE = pathlib.Path(__file__).resolve().parents[1]
SITE = 'https://getmcpindex.com'
NOW = datetime.datetime.now(datetime.timezone.utc)
LONG = 'Query PostgreSQL databases with read-only SQL from any MCP client.'


def record(name, description, npm=None):
    updated = (NOW - datetime.timedelta(days=1)).isoformat().replace('+00:00', 'Z')
    published = (NOW - datetime.timedelta(days=5)).isoformat().replace('+00:00', 'Z')
    server = {'name': name, 'title': name.split('/')[-1], 'description': description, 'version': '1.0.0', 'packages': []}
    if npm:
        server['packages'] = [{'registryType': 'npm', 'identifier': '@example/' + name.split('/')[-1], 'transport': {'type': 'stdio'}}]
        server['repository'] = {'url': 'https://github.com/example/' + name.split('/')[-1], 'source': 'github'}
    return {'server': server, '_meta': {OFFICIAL: {'isLatest': True, 'status': 'active', 'publishedAt': published, 'updatedAt': updated}}}


class IndexTierPolicy(unittest.TestCase):
    TIER = ['org.example/alpha', 'org.example/beta']
    OUT = ['org.example/thin', 'org.example/unused', 'org.example/terse']

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = pathlib.Path(cls.temp.name); repo = root / 'repo'; repo.mkdir()
        for f in ['index.source.html', 'packed_pages.js', 'vercel.json', 'style.css', 'app.js']:
            shutil.copyfile(SOURCE / f, repo / f)
        (repo / 'route-history.json').write_text(json.dumps({'schema_version': 1, 'routes': {}}))
        records = [record('org.example/alpha', LONG, npm=5000), record('org.example/beta', LONG, npm=900),
                   record('org.example/thin', 'MCP server'), record('org.example/unused', LONG, npm=3),
                   record('org.example/terse', 'Short note', npm=700)]
        signals = {'schema_version': 1, 'servers': {
            'org.example/alpha': {'npm_weekly': 5000}, 'org.example/beta': {'npm_weekly': 900},
            'org.example/unused': {'npm_weekly': 3}, 'org.example/terse': {'npm_weekly': 700}}}
        (root / 'signals.json.gz').write_bytes(gzip.compress(json.dumps(signals).encode()))
        capture = root / 'capture'; out = root / 'built'
        page = json.dumps({'servers': records, 'metadata': {'count': len(records)}}).encode()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            collect(capture, fetch=lambda _: page, delay=0)
            build(capture, out, repo, signals=root / 'signals.json.gz')
        cls.static = out / '.vercel/output/static'
        func = out / '.vercel/output/functions/details.func'
        cls.index = json.loads((func / 'pages.json').read_text())
        pack = (func / 'pages.bin').read_bytes(); dictionary = (func / 'dictionary.bin').read_bytes()

        def body(slug):
            row = cls.index[slug]
            return zlib.decompressobj(-15, zdict=dictionary).decompress(pack[row['offset']:row['offset'] + row['length']]).decode()
        cls.body = staticmethod(body)
        cls.slug = {v['identity']: slug for slug, v in cls.index.items() if v.get('state') == 'current'}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def noindexed(self, html):
        return bool(re.search(r'<meta name="robots" content="[^"]*noindex', html))

    def sitemap_urls(self):
        text = (self.static / 'sitemap.xml').read_text()
        urls = re.findall(r'<loc>([^<]+)</loc>', text)
        if '<sitemapindex' in text:
            urls = [u for name in urls for u in re.findall(r'<loc>([^<]+)</loc>', (self.static / name.rsplit('/', 1)[1]).read_text())]
        return urls

    def server_urls(self, text):
        return set(re.findall(r'getmcpindex\.com/s/([a-z0-9-]+)', text))

    def test_sitemap_server_count_equals_snapshot_indexable_count(self):
        snapshot = json.loads((self.static / 'snapshot.json').read_text())
        listed = [u for u in self.sitemap_urls() if '/s/' in u]
        self.assertEqual(snapshot['indexable_policy']['indexable_pages'], len(self.TIER))
        self.assertEqual(len(listed), snapshot['indexable_policy']['indexable_pages'])
        self.assertEqual({u.rstrip('/').rsplit('/', 1)[1] for u in listed}, {self.slug[n] for n in self.TIER})

    def test_page_outside_the_tier_is_noindex_follow_but_still_published(self):
        for name in self.OUT:
            body = self.body(self.slug[name])
            self.assertIn('<meta name="robots" content="noindex,follow">', body, name)
            self.assertNotIn(SITE + '/s/' + self.slug[name], ' '.join(self.sitemap_urls()), name)
        self.assertIn('href="/s/' + self.slug['org.example/thin'] + '"', (self.static / 'index.html').read_text())

    def test_page_inside_the_tier_is_indexable(self):
        for name in self.TIER:
            body = self.body(self.slug[name])
            self.assertFalse(self.noindexed(body), name)
            self.assertIn('rel="canonical" href="' + SITE + '/s/' + self.slug[name], body, name)

    def test_hubs_guides_and_trust_pages_stay_indexable(self):
        urls = set(self.sitemap_urls())
        for path in ('categories', 'servers', 'stats', 'ai', 'about', 'contact', 'editorial-policy', 'privacy', 'terms', 'best-mcp-servers'):
            self.assertIn(SITE + '/' + path + '/', urls, path)
            self.assertFalse(self.noindexed((self.static / path / 'index.html').read_text()), path)
        guides = [u for u in urls if '/guides/' in u]
        self.assertTrue(guides)
        for u in guides:
            self.assertFalse(self.noindexed((self.static / u.split('.com/')[1] / 'index.html').read_text()), u)

    def test_llms_full_and_feeds_list_only_the_tier(self):
        want = {self.slug[n] for n in self.TIER}
        self.assertEqual(self.server_urls((self.static / 'llms-full.txt').read_text()), want)
        self.assertEqual(self.server_urls((self.static / 'feed.json').read_text()), want)
        self.assertEqual(self.server_urls((self.static / 'rss.xml').read_text()), want)
        self.assertEqual(self.server_urls((self.static / 'llms.txt').read_text()) - want, set())

    def test_ai_json_counts_match_the_sitemap(self):
        ai = json.loads((self.static / '.well-known/ai.json').read_text())
        self.assertEqual(ai['counts']['indexablePages'], len([u for u in self.sitemap_urls() if '/s/' in u]))


class SearchProvenAndCrawlBudget(unittest.TestCase):
    setUpClass = classmethod(IndexTierPolicy.setUpClass.__func__)
    tearDownClass = classmethod(IndexTierPolicy.tearDownClass.__func__)
    noindexed = IndexTierPolicy.noindexed
    sitemap_urls = IndexTierPolicy.sitemap_urls
    """Dec 16 fixes: pages that earned search traffic stay offered; catalog pagination is not offered."""

    def test_search_proven_list_is_committed_and_well_formed(self):
        doc = json.loads((SOURCE / 'search_proven.json').read_text())
        slugs = doc['slugs']
        self.assertEqual(slugs, sorted(set(slugs)))
        for slug in slugs:
            self.assertRegex(slug, r'^[a-z0-9-]+$')
        for slug in ('io-github-alteraidev-stripe-mcp', 'com-handlehaul-social-data', 'com-playgama-developer-cabinet'):
            self.assertIn(slug, slugs)

    def test_search_proven_page_outside_the_usage_tier_is_indexable(self):
        import build_data
        proven = build_data.search_proven()
        rows = [{'name': 'org.example/thin', 'slug': sorted(proven)[0], 'description': 'MCP server'},
                {'name': 'org.example/other', 'slug': 'org-example-not-proven-page', 'description': 'MCP server'}]
        build_data.mark_index_tier(rows)
        self.assertTrue(build_data.indexable(rows[0]))
        self.assertFalse(build_data.indexable(rows[1]))

    def test_catalog_pages_after_the_first_are_noindex_follow_and_not_in_the_sitemap(self):
        urls = self.sitemap_urls()
        self.assertFalse([u for u in urls if re.search(r'/catalog/\d+/', u)])
        self.assertIn(SITE + '/', urls)
        self.assertFalse(self.noindexed((self.static / 'index.html').read_text()))


    def test_rendered_catalog_pages_after_the_first_carry_noindex_follow(self):
        from render_catalog import render
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            data = {'generated_at': '2026-12-01T00:00:00Z', 'servers': [
                {'name': f'org.example/s-{n}', 'title': f'S {n}', 'description': 'A server.', 'updated_at': '2026-12-01'} for n in range(250)]}
            (root / 'data.json').write_text(json.dumps(data))
            result = render(root, (SOURCE / 'index.source.html').read_text())
            self.assertGreaterEqual(result['pages'], 3)
            self.assertFalse(self.noindexed((root / 'index.html').read_text()))
            for n in range(2, result['pages'] + 1):
                self.assertIn('<meta name="robots" content="noindex,follow">', (root / 'catalog' / str(n) / 'index.html').read_text(), n)


class IndexableLinksFirst(unittest.TestCase):
    """Home, category and product hub lists put indexable servers first, keeping each group's order."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SOURCE / 'scripts'))
        import preview_concept_d
        cls.temp = tempfile.TemporaryDirectory()
        cls.site = preview_concept_d.build(pathlib.Path(cls.temp.name) / 'site')
        cls.data = json.loads((cls.site / 'data.json').read_text())
        import build_data
        build_data.mark_index_tier(cls.data['servers'] + (cls.data.get('extended') or []))
        cls.tier = {x['slug'] for x in cls.data['servers'] + (cls.data.get('extended') or []) if build_data.indexable(x)}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def rows_between(self, html, start, end=None):
        a = html.index(start)
        b = html.index(end, a) if end else len(html)
        return re.findall(r'href="/s/([a-z0-9-]+)"', html[a:b])

    def assert_indexable_first(self, slugs, label):
        flags = [s in self.tier for s in slugs]
        self.assertIn(True, flags, label + ': fixture has no indexable server')
        self.assertIn(False, flags, label + ': fixture has no out-of-tier server, test cannot see the order')
        first_out = flags.index(False)
        self.assertNotIn(True, flags[first_out:], label + ': an indexable server is listed after an out-of-tier one')

    def test_home_rows_list_indexable_servers_first(self):
        html = (self.site / 'index.html').read_text()
        self.assert_indexable_first(self.rows_between(html, '<div class="rows" id="rows">', '<div class="more"'), 'home')

    def test_category_lists_put_indexable_servers_first(self):
        checked = 0
        for p in sorted((self.site / 'category').glob('*/index.html')):
            html = p.read_text()
            for sec in ('id="recent"', 'id="maintained"'):
                if sec not in html:
                    continue
                slugs = self.rows_between(html, sec, '</section>')
                flags = [s in self.tier for s in slugs]
                if True in flags and False in flags:
                    self.assert_indexable_first(slugs, f'{p.parent.name} {sec}')
                    checked += 1
        self.assertTrue(checked, 'no category list mixed indexable and out-of-tier servers')

    def test_product_hub_newest_list_puts_indexable_servers_first(self):
        checked = 0
        for p in sorted((self.site / 'servers').glob('*/index.html')):
            html = p.read_text()
            marker = 'newest first' if 'newest first' in html else 'indexable servers first'
            if marker not in html:
                continue
            a = html.index(marker)
            tail = html[a:]
            slugs = re.findall(r'<a class="row" href="/s/([a-z0-9-]+)"', tail[:tail.index('</div>\n')] if '</div>\n' in tail else tail)
            flags = [s in self.tier for s in slugs]
            if True in flags and False in flags:
                self.assert_indexable_first(slugs, p.parent.name)
                checked += 1
        self.assertTrue(checked, 'no product hub list mixed indexable and out-of-tier servers')


class IndexableLinksFirstOnHubs(unittest.TestCase):
    """Crafted hubs where newer out-of-tier servers would otherwise be listed before older indexable ones."""

    def server(self, name, desc, updated, npm=None, stars=None):
        x = {'name': name, 'title': name.split('/')[-1], 'description': desc, 'transport': 'Remote', 'updated_at': updated,
             'slug': re.sub('[^a-z0-9]+', '-', name.lower()).strip('-'), 'category': 'Databases'}
        if npm is not None:
            x['npm_weekly'] = npm
        if stars is not None:
            x['github'] = {'stars': stars}
            x['repository'] = 'https://github.com/' + name
        return x

    def data(self):
        rows = []
        # newest six are out of tier (no use signals); older six are in tier (npm use)
        for i in range(6):
            rows.append(self.server(f'org.example/pg-thin-{i}', 'PostgreSQL tools', f'2026-12-{15 - i:02d}T00:00:00Z'))
        for i in range(6):
            rows.append(self.server(f'org.example/pg-used-{i}', 'Query PostgreSQL databases with read-only SQL from any MCP client.', f'2026-12-{8 - i:02d}T00:00:00Z', npm=500 + i))
        return {'generated_date': '2026-12-16', 'generated_at': '2026-12-16T00:00:00Z', 'server_count': len(rows), 'servers': rows, 'extended': []}

    def flags(self, slugs, data):
        import build_data
        tier = {x['slug'] for x in data['servers'] if build_data.indexable(x)}
        return [s in tier for s in slugs]

    def check_first(self, flags, label):
        self.assertIn(True, flags, label)
        self.assertIn(False, flags, label)
        self.assertNotIn(True, flags[flags.index(False):], label + ': indexable server listed after an out-of-tier one')

    def test_category_recent_list_puts_indexable_servers_first(self):
        import build_data, hubs
        data = self.data()
        build_data.mark_index_tier(data['servers'])
        with tempfile.TemporaryDirectory() as d:
            hubs.write(d, data)
            html = (pathlib.Path(d) / 'category/databases/index.html').read_text()
        a = html.index('id="recent"')
        slugs = re.findall(r'href="/s/([a-z0-9-]+)"', html[a:html.index('</section>', a)])
        self.assertEqual(len(slugs), 12)
        self.check_first(self.flags(slugs, data), 'category recent')
        self.assertEqual([s for s in slugs if 'thin' in s], [f'org-example-pg-thin-{i}' for i in range(6)], 'out-of-tier order changed')

    def test_product_hub_list_puts_indexable_servers_first(self):
        import build_data, hubs
        data = self.data()
        build_data.mark_index_tier(data['servers'])
        with tempfile.TemporaryDirectory() as d:
            hubs.write_topics(d, data)
            pages = list((pathlib.Path(d) / 'servers').glob('*/index.html'))
            self.assertTrue(pages)
            html = pages[0].read_text()
        slugs = re.findall(r'<a class="row" href="/s/([a-z0-9-]+)"', html)
        self.assertTrue(slugs)
        self.check_first(self.flags(slugs, data), 'product hub ' + pages[0].parent.name)


class ReleaseBuildHomeListsIndexableFirst(unittest.TestCase):
    """The release pipeline renders the home page from data.json with index_tier stripped,
    so the tier must be handed to the renderer explicitly."""

    def test_pipeline_home_rows_list_indexable_servers_first(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = pathlib.Path(temp.name); repo = root / 'repo'; repo.mkdir()
        for f in ['index.source.html', 'packed_pages.js', 'vercel.json', 'style.css', 'app.js']:
            shutil.copyfile(SOURCE / f, repo / f)
        (repo / 'route-history.json').write_text(json.dumps({'schema_version': 1, 'routes': {}}))
        # newest servers are out of tier; older ones are in tier
        records = [record('org.example/thin', 'MCP server'), record('org.example/unused', LONG, npm=3),
                   record('org.example/alpha', LONG, npm=5000), record('org.example/beta', LONG, npm=900)]
        for i, days in enumerate((1, 2, 6, 7)):
            records[i]['_meta'][OFFICIAL]['updatedAt'] = (NOW - datetime.timedelta(days=days)).isoformat().replace('+00:00', 'Z')
        signals = {'schema_version': 1, 'servers': {
            'org.example/alpha': {'npm_weekly': 5000}, 'org.example/beta': {'npm_weekly': 900}, 'org.example/unused': {'npm_weekly': 3}}}
        (root / 'signals.json.gz').write_bytes(gzip.compress(json.dumps(signals).encode()))
        capture = root / 'capture'; out = root / 'built'
        page = json.dumps({'servers': records, 'metadata': {'count': len(records)}}).encode()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            collect(capture, fetch=lambda _: page, delay=0)
            build(capture, out, repo, signals=root / 'signals.json.gz')
        static = out / '.vercel/output/static'
        urls = re.findall(r'<loc>([^<]+)</loc>', (static / 'sitemap.xml').read_text())
        tier = {u.rstrip('/').rsplit('/', 1)[1] for u in urls if '/s/' in u}
        html = (static / 'index.html').read_text()
        a = html.index('<div class="rows" id="rows">')
        slugs = re.findall(r'href="/s/([a-z0-9-]+)"', html[a:html.index('<div class="more"', a)])
        flags = [s in tier for s in slugs]
        self.assertEqual(len(slugs), 4)
        self.assertIn(True, flags); self.assertIn(False, flags)
        self.assertNotIn(True, flags[flags.index(False):], 'release home lists an indexable server after an out-of-tier one: ' + repr(list(zip(slugs, flags))))


if __name__ == '__main__':
    unittest.main()
