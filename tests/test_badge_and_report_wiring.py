"""The README badge and the weekly report are wired into the release: routes, files, state, links, sitemap, llms.txt."""
import contextlib, datetime, gzip, io, json, pathlib, re, shutil, tempfile, unittest, zlib
from registry_collect import collect, OFFICIAL
from release_pipeline import build
import shell
import state_report

SOURCE = pathlib.Path(__file__).resolve().parents[1]
SITE = 'https://getmcpindex.com'


def ts(days_ago):
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_ago)).isoformat().replace('+00:00', 'Z')


def record(name, days=1):
    meta = {'isLatest': True, 'status': 'active', 'publishedAt': ts(days + 5), 'updatedAt': ts(days)}
    return {'server': {'name': name, 'title': name.split('/')[-1], 'description': 'Publisher declaration for a test server', 'version': '1.0.0',
                       'packages': [{'registryType': 'npm', 'identifier': '@example/' + name.split('/')[-1], 'transport': {'type': 'stdio'}}]},
            '_meta': {OFFICIAL: meta}}


class Wiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = pathlib.Path(cls.temp.name); repo = root / 'repo'; repo.mkdir()
        for f in ['index.source.html', 'packed_pages.js', 'vercel.json', 'style.css', 'app.js']:
            shutil.copyfile(SOURCE / f, repo / f)
        records = [record('org.example/alpha'), record('org.example/beta')]
        (repo / 'route-history.json').write_text(json.dumps({'schema_version': 1, 'routes': {}}))
        prior_week = state_report.compute({'generated_at': '2026-01-02T09:00:00+00:00', 'generated_date': '2026-01-02', 'registry_records': 1, 'outside_window_count': 0,
                                           'deprecated_count': 0, 'deleted_count': 0, 'new_this_week': 1, 'servers': []}, {})
        (repo / '.catalog-state.json.gz').write_bytes(gzip.compress(json.dumps({'state_reports': {'2026-w01': prior_week}}).encode()))
        capture = root / 'capture'; cls.out = root / 'built'
        page = json.dumps({'servers': records, 'metadata': {'count': len(records)}}).encode()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            collect(capture, fetch=lambda _: page, delay=0)
            cls.manifest = build(capture, cls.out, repo)
        cls.output = cls.out / '.vercel/output'; cls.static = cls.output / 'static'

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def routes(self):
        return json.loads((self.output / 'config.json').read_text())['routes']

    def detail(self, slug):
        func = self.output / 'functions/details.func'
        pages = json.loads((func / 'pages.json').read_text()); pack = (func / 'pages.bin').read_bytes(); dictionary = (func / 'dictionary.bin').read_bytes()
        row = pages[slug]; d = zlib.decompressobj(-15, zdict=dictionary)
        return d.decompress(pack[row['offset']:row['offset'] + row['length']]).decode()

    def test_badge_routes_go_to_the_one_api_function_before_the_filesystem(self):
        routes = self.routes()
        srcs = [r.get('src') for r in routes]
        fs = next(i for i, r in enumerate(routes) if r.get('handle') == 'filesystem')
        light = next(r for r in routes if r.get('src') == '/badge/listed/([a-z0-9-]+)\\.svg')
        dark = next(r for r in routes if r.get('src') == '/badge/listed-dark/([a-z0-9-]+)\\.svg')
        self.assertEqual(light['dest'], '/api?mcp_route=badge&slug=$1')
        self.assertEqual(dark['dest'], '/api?mcp_route=badge&slug=$1&theme=dark')
        self.assertLess(srcs.index(light['src']), fs)
        self.assertIn({'src': '/badge/?', 'dest': '/badge/index.html'}, routes)
        self.assertIn({'src': '/state-of-mcp/?', 'dest': '/state-of-mcp/index.html'}, routes)
        self.assertIn({'src': '/state-of-mcp/([0-9]{4}-w[0-9]{2})/?', 'dest': '/state-of-mcp/$1/index.html'}, routes)
        self.assertTrue((self.output / 'functions/api.func/badge.js').is_file())
        # Not one SVG file per server: the badge is a route, the release keeps its file budget.
        self.assertFalse((self.static / 'badge/listed').exists())

    def test_badge_page_and_report_pages_are_written_and_in_the_sitemap(self):
        self.assertTrue((self.static / 'badge/index.html').is_file())
        self.assertTrue((self.static / 'state-of-mcp/index.html').is_file())
        self.assertTrue((self.static / 'state-of-mcp/2026-w01/index.html').is_file())
        sitemap = ''.join(p.read_text() for p in self.static.glob('sitemap*.xml'))
        for url in ('/state-of-mcp/', '/badge/', '/state-of-mcp/2026-w01/'):
            self.assertIn(SITE + url + '<', sitemap)

    def test_report_history_persists_in_catalog_state_but_not_in_the_browser_download(self):
        public = json.loads((self.static / 'data.json').read_text())
        self.assertNotIn('state_reports', public)
        state = json.loads(gzip.decompress((self.out / '.catalog-state.json.gz').read_bytes()))
        weeks = state['state_reports']
        self.assertIn('2026-w01', weeks)
        now = datetime.date.fromisoformat(state['generated_date']).isocalendar()
        self.assertIn(f'{now[0]}-w{now[1]:02d}', weeks)
        self.assertEqual(weeks[f'{now[0]}-w{now[1]:02d}']['listed'], 2)

    def test_llms_txt_lists_the_report_and_the_badge(self):
        llms = (self.static / 'llms.txt').read_text()
        self.assertIn(SITE + '/state-of-mcp/', llms)
        self.assertIn(SITE + '/badge/', llms)

    def test_every_server_page_carries_the_badge_slot(self):
        # The packed detail function is within ~26 MB of its cap; full snippets on ~60k pages cost ~25 MB,
        # so the page ships an empty slot and site.js (tests/badge-embed.test.mjs) builds the section.
        self.assertIn('<div id="badge" data-badge hidden></div>', self.detail('org-example-alpha'))

    def test_footer_home_and_servers_hub_link_the_report(self):
        foot = shell.footer()
        self.assertIn('href="/state-of-mcp/"', foot)
        self.assertIn('href="/badge/"', foot)
        self.assertIn('href="/state-of-mcp/"', (self.static / 'index.html').read_text())
        self.assertIn('href="/state-of-mcp/"', (self.static / 'servers/index.html').read_text())
        self.assertIn('href="/state-of-mcp/"', (self.static / 'stats/index.html').read_text())

    def test_badge_explainer_has_light_dark_and_picture_snippets(self):
        html = (self.static / 'badge/index.html').read_text()
        self.assertIn('<link rel="canonical" href="https://getmcpindex.com/badge/">', html)
        self.assertIn('/badge/listed-dark/', html)
        self.assertIn('prefers-color-scheme: dark', html)
        self.assertGreaterEqual(html.count('class="copy"'), 3)


if __name__ == '__main__':
    unittest.main()
