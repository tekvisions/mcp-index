"""Index-tier policy: search engines are offered only the high-value server tier.

Every other listed server stays published and linked for visitors with
noindex,follow. The sitemap, llms-full.txt and the feeds list the same set.
Hubs, categories, guides and trust pages stay indexable.
"""
import contextlib, datetime, gzip, io, json, pathlib, re, shutil, tempfile, unittest, zlib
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


if __name__ == '__main__':
    unittest.main()
