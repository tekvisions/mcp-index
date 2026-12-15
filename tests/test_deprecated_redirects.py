"""Deprecated duplicates with a reviewed successor answer 301 to the successor's page.

Super Agent OS (formerly Super Artifacts): the registry marks
io.github.Super-Artifacts/super-artifacts and io.github.Superbelt/super-artifacts
deprecated with "Renamed to Super Agent OS. Use io.github.super-agent-os/super-artifacts".
Their retained URLs stay in route history and the package, leave the sitemap, and
redirect permanently to the canonical page instead of serving the old reference.
"""
import contextlib, datetime, gzip, io, json, pathlib, shutil, subprocess, tempfile, unittest, zlib
import release_pipeline
from registry_collect import collect, OFFICIAL

SOURCE = pathlib.Path(__file__).resolve().parents[1]
CANON = 'io.github.super-agent-os/super-artifacts'
OLD = {'io-github-super-artifacts-super-artifacts': 'io.github.Super-Artifacts/super-artifacts',
       'io-github-superbelt-super-artifacts': 'io.github.Superbelt/super-artifacts'}
CANON_SLUG = 'io-github-super-agent-os-super-artifacts'
MSG = 'Renamed to Super Agent OS. Use io.github.super-agent-os/super-artifacts at https://mcp.superagentos.sh/mcp'


def ts(days_ago=1):
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_ago)).isoformat().replace('+00:00', 'Z')


def record(name, status='active', message=None):
    meta = {'isLatest': True, 'status': status, 'publishedAt': ts(6), 'updatedAt': ts(1)}
    if message:
        meta['statusMessage'] = message
    return {'server': {'name': name, 'title': name.split('/')[-1], 'description': 'Publisher declaration for the test fixture', 'version': '1.0.0',
                       'remotes': [{'type': 'streamable-http', 'url': 'https://example.com/mcp'}]}, '_meta': {OFFICIAL: meta}}


def canonical_record(status):
    row = record(CANON, status)
    row['server']['description'] = 'Publisher declaration of the renamed Super Agent OS server for the test fixture'
    return row


class DeprecatedRedirects(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name); self.repo = self.root / 'repo'; self.repo.mkdir()
        for f in ['index.source.html', 'packed_pages.js', 'vercel.json', 'style.css', 'app.js', 'og.png', 'og-20261030.png']:
            shutil.copyfile(SOURCE / f, self.repo / f)

    def build(self, records, history, name='built'):
        capture = self.root / ('capture-' + name); out = self.root / name
        page = json.dumps({'servers': records, 'metadata': {'count': len(records)}}).encode()
        (self.repo / 'route-history.json').write_text(json.dumps({'schema_version': 1, 'routes': history}))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            collect(capture, fetch=lambda _: page, delay=0)
            return release_pipeline.build(capture, out, self.repo, signals=self.signals()), out

    def signals(self):
        # The canonical successor is in the high-value index tier (description and real use), so its page is offered to search engines.
        path = self.root / 'signals.json.gz'
        path.write_bytes(gzip.compress(json.dumps({'schema_version': 1, 'servers': {CANON: {'npm_weekly': 5000}}}).encode()))
        return path

    def pages(self, out):
        func = out / '.vercel/output/functions/details.func'
        pages = json.loads((func / 'pages.json').read_text()); pack = (func / 'pages.bin').read_bytes(); dictionary = (func / 'dictionary.bin').read_bytes()
        def body(slug):
            row = pages[slug]; d = zlib.decompressobj(-15, zdict=dictionary)
            return d.decompress(pack[row['offset']:row['offset'] + row['length']]).decode()
        return pages, body

    def history(self):
        h = {CANON_SLUG: {'name': CANON, 'title': 'Super Agent OS'}, 'other-old': {'name': 'org.example/other-old', 'title': 'Other'}}
        h.update({slug: {'name': name, 'title': 'Super Artifacts'} for slug, name in OLD.items()})
        return h

    def records(self, canon_status='active', old_status='deprecated'):
        return [record('org.example/keeper'), canonical_record(canon_status), record('org.example/other-old', 'deprecated', 'Superseded by ' + CANON)] + [record(n, old_status, MSG) for n in OLD.values()]

    def serve(self, out, urls):
        func = out / '.vercel/output/functions/details.func'
        js = ("const f=require(process.argv[1]+'/index.js');const out=[];"
              "for (const [m,u] of JSON.parse(process.argv[2])) {const r={h:{},statusCode:0,setHeader(k,v){this.h[k.toLowerCase()]=v},end(b){out.push([this.statusCode,this.h,b?String(b):''])}};f({method:m,url:u},r);}"
              "console.log(JSON.stringify(out));")
        return json.loads(subprocess.run(['node', '-e', js, str(func), json.dumps(urls)], capture_output=True, text=True, check=True).stdout)

    def test_reviewed_deprecated_duplicates_redirect_to_the_canonical_page(self):
        manifest, out = self.build(self.records(), self.history())
        pages, body = self.pages(out)
        for slug in OLD:
            self.assertEqual(pages[slug]['state'], 'deprecated_redirect')
            self.assertEqual(pages[slug]['redirect'], CANON_SLUG)
            self.assertEqual(pages[slug]['identity'], OLD[slug])
        self.assertEqual(pages[CANON_SLUG]['state'], 'current')
        # Route history keeps every old identity; nothing is deleted.
        saved = json.loads((out / 'route-history.json').read_text())['routes']
        for slug, name in OLD.items():
            self.assertEqual(saved[slug]['name'], name)
        self.assertEqual(manifest['historical_routes_missing'], [])
        # Not in any sitemap.
        sitemaps = ''.join(p.read_text() for p in (out / '.vercel/output/static').glob('sitemap*.xml'))
        for slug in OLD:
            self.assertNotIn('/s/' + slug, sitemaps)
        self.assertIn('/s/' + CANON_SLUG, sitemaps)
        # The real handler answers 301 with the canonical Location for both slash forms and HEAD.
        urls = [['GET', '/s/' + s] for s in OLD] + [['GET', '/s/' + s + '/'] for s in OLD] + [['HEAD', '/details?route=' + s] for s in OLD] + [['GET', '/s/' + CANON_SLUG]]
        res = self.serve(out, urls)
        for status, headers, _ in res[:-1]:
            self.assertEqual(status, 301)
            self.assertEqual(headers.get('location'), 'https://getmcpindex.com/s/' + CANON_SLUG)
        self.assertEqual(res[-1][0], 200)
        self.assertIn('rel="canonical" href="https://getmcpindex.com/s/' + CANON_SLUG + '"', res[-1][2])

    def test_other_deprecated_references_and_reactivated_records_are_unchanged(self):
        _, out = self.build(self.records(), self.history(), 'others')
        pages, body = self.pages(out)
        self.assertEqual(pages['other-old']['state'], 'deprecated_reference')
        self.assertNotIn('redirect', pages['other-old'])
        self.assertIn('historical registry reference', body('other-old'))
        # If an old record is active again, it is listed normally and never redirected.
        _, out2 = self.build(self.records(old_status='active'), self.history(), 'reactivated')
        pages2, _ = self.pages(out2)
        for slug in OLD:
            self.assertEqual(pages2[slug]['state'], 'current')
            self.assertNotIn('redirect', pages2[slug])

    def test_no_redirect_when_the_successor_is_not_a_listed_page(self):
        _, out = self.build(self.records(canon_status='deprecated'), self.history(), 'nosucc')
        pages, body = self.pages(out)
        for slug in OLD:
            self.assertEqual(pages[slug]['state'], 'deprecated_reference')
            self.assertNotIn('redirect', pages[slug])

    def test_release_verifier_accepts_the_redirect_and_rejects_a_wrong_target(self):
        from verify_release import verify
        _, out = self.build(self.records(), self.history(), 'verify')
        root = out / '.vercel/output'
        pages = json.loads((root / 'functions/details.func/pages.json').read_text())
        files = {str(p.relative_to(root)): p for p in root.rglob('*') if p.is_file()}
        pack = (root / 'functions/details.func/pages.bin').read_bytes(); dictionary = (root / 'functions/details.func/dictionary.bin').read_bytes()
        def decoded(slug):
            row = pages[slug]; d = zlib.decompressobj(-15, zdict=dictionary)
            return d.decompress(pack[row['offset']:row['offset'] + row['length']])
        sec = {'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "frame-ancestors 'none'"}
        target = {'location': 'https://getmcpindex.com/s/' + CANON_SLUG}
        def make(location):
            def fetch(url, method):
                path = url.split('.app', 1)[1] if '.app' in url else '/' + url.split('https://', 1)[1].split('/', 1)[1]
                if path.startswith('/s/'):
                    slug = path[3:].strip('/')
                    if slug not in pages:
                        return 404, dict(sec), b'Page not found'
                    if pages[slug].get('redirect'):
                        return 301, {**sec, 'location': location}, b''
                    b = decoded(slug)
                    return 200, {**sec, 'X-Robots-Tag': 'noindex', 'X-Content-SHA256': pages[slug]['sha256']}, b if method == 'GET' else b''
                rel = 'static' + (path if path != '/' else '/index.html')
                if path.startswith('/catalog/'):
                    rel = 'static' + path + 'index.html'
                p = root / rel
                if not p.is_file():
                    return 404, dict(sec), b''
                return 200, {**sec, 'X-Robots-Tag': 'noindex'}, p.read_bytes() if method == 'GET' else b''
            return fetch
        origin = 'https://mcp-index-test-techtalevisions-projects.vercel.app'
        r = verify(out, origin, self.root / 'ok.json', all_historical=True, fetcher=make(target['location']), delay=0)
        self.assertEqual(r['status'], 'passed')
        with self.assertRaisesRegex(Exception, 'mismatch|redirect'):
            verify(out, origin, self.root / 'bad.json', all_historical=True, fetcher=make('https://getmcpindex.com/s/somewhere-else'), delay=0)


if __name__ == '__main__':
    unittest.main()
