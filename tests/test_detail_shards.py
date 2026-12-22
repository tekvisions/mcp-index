"""Detail pages must stay deployable as the catalog grows.

Actions run 51121711942 packed 103,398 routes into one details.func:
pages.bin 200,533,018 + pages.json 23,149,527 = 223,717,410 function bytes
and 304,044,831 package bytes, over the 220 MB / 300 MB guards.
The runtime index gzips to 7,402,490 bytes. Prefix shards keep each
function well under MAX_FUNCTION_BYTES with room for catalog growth.
"""
import contextlib, datetime, gzip, io, json, pathlib, re, shutil, subprocess, tempfile, unittest
from registry_collect import collect, OFFICIAL
import release_pipeline
from release_pipeline import build, verify_package, MAX_FUNCTION_BYTES, MAX_PACKAGE_BYTES, MAX_FILES

SOURCE = pathlib.Path(__file__).resolve().parents[1]
RECENT = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).isoformat().replace('+00:00', 'Z')
FAILED_PACKAGE_BYTES = 304_044_831
FAILED_FUNCTION_BYTES = 223_717_410
FAILED_PAGES_BIN = 200_533_018
FAILED_PAGES_JSON = 23_149_527
FAILED_PAGES_JSON_GZ = 7_402_490
FAILED_ROUTES = 103_398
# Largest measured prefix shard of that release (pages.bin only).
FAILED_LARGEST_SHARD_BIN = 33_886_639


def source_page():
    servers = []
    for name in ('org.example/alpha', 'io.github.example/one', 'com.example/tool', 'zeta.example/last'):
        servers.append({'server': {'name': name, 'title': name.split('/')[-1], 'description': 'Publisher declaration of a documented server', 'version': '1.0.0', 'packages': []},
                        '_meta': {OFFICIAL: {'isLatest': True, 'status': 'active', 'publishedAt': RECENT}}})
    return json.dumps({'servers': servers, 'metadata': {'count': len(servers)}}).encode()


class DetailShards(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name); self.repo = self.root / 'repo'; self.repo.mkdir()
        self.capture = self.root / 'capture'; self.out = self.root / 'built'
        with contextlib.redirect_stdout(io.StringIO()):
            collect(self.capture, fetch=lambda _: source_page(), delay=0)
        for name in ('index.source.html', 'packed_pages.js', 'vercel.json', 'style.css', 'app.js'):
            shutil.copyfile(SOURCE / name, self.repo / name)
        (self.repo / 'route-history.json').write_text(json.dumps({'schema_version': 1, 'routes': {
            'original-alpha': {'name': 'org.example/alpha', 'title': 'Alpha'}}}))

    def build(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return build(self.capture, self.out, self.repo)

    def output(self):
        return self.out / '.vercel/output'

    def detail_funcs(self):
        return sorted((self.output() / 'functions').glob('details*.func'))

    def test_runtime_index_is_gzipped_and_not_stored_as_raw_json(self):
        self.build()
        funcs = self.detail_funcs()
        self.assertGreaterEqual(len(funcs), 2, [p.name for p in funcs])
        for func in funcs:
            self.assertFalse((func / 'pages.json').exists(), func.name)
            gz = func / 'pages.json.gz'
            self.assertTrue(gz.is_file(), func.name)
            raw = gzip.decompress(gz.read_bytes())
            pages = json.loads(raw)
            self.assertIsInstance(pages, dict)
            if pages:
                self.assertLess(gz.stat().st_size, len(raw))
                row = next(iter(pages.values()))
                for key in ('offset', 'length', 'bytes', 'sha256', 'identity', 'state'):
                    self.assertIn(key, row)

    def test_each_detail_function_stays_under_the_function_budget(self):
        manifest = self.build()
        funcs = self.detail_funcs()
        self.assertEqual(len(funcs), release_pipeline.DETAIL_SHARD_COUNT)
        largest = 0
        for func in funcs:
            size = sum(p.stat().st_size for p in func.iterdir() if p.is_file())
            largest = max(largest, size)
            self.assertLessEqual(size, MAX_FUNCTION_BYTES, func.name)
            self.assertEqual(json.loads((func / '.vc-config.json').read_text())['maxDuration'], 5)
        self.assertLess(largest, MAX_FUNCTION_BYTES)
        self.assertLess(len(manifest['files']), MAX_FILES)
        self.assertLess(sum(x['bytes'] for x in manifest['files']), MAX_PACKAGE_BYTES)
        verify_package(self.out)

    def test_every_slug_is_packed_in_the_shard_config_routes_to(self):
        self.build()
        output = self.output()
        pages = release_pipeline.load_pages(output)
        self.assertEqual(set(pages), {'original-alpha', 'io-github-example-one', 'com-example-tool', 'zeta-example-last'})
        routes = json.loads((output / 'config.json').read_text())['routes']
        self.assertLess(len(routes), 2048)
        detail_routes = [r for r in routes if str(r.get('dest', '')).startswith('/details-')]
        self.assertGreaterEqual(len(detail_routes), release_pipeline.DETAIL_SHARD_COUNT)
        self.assertFalse(any(r.get('dest') == '/details?route=$1' for r in routes))
        for slug in pages:
            shard = release_pipeline.detail_shard(slug)
            func = output / 'functions' / f'details-{shard}.func'
            shard_pages = release_pipeline.read_page_index(func)
            self.assertIn(slug, shard_pages)
            dest = None
            path = f'/s/{slug}/'
            for route in routes:
                src = route.get('src')
                if not src or route.get('continue') or route.get('has'):
                    continue
                if re.fullmatch(src, path):
                    dest = route.get('dest')
                    break
            self.assertEqual(dest, f'/details-{shard}?route=$1', slug)

    def test_sharded_handler_serves_gzip_index_and_keeps_public_paths(self):
        self.build()
        pages = release_pipeline.load_pages(self.output())
        slug = 'io-github-example-one'
        shard = release_pipeline.detail_shard(slug)
        handler = self.output() / 'functions' / f'details-{shard}.func' / 'index.js'
        script = r'''
const handler = require(process.argv[1]);
const http = require('node:http');
(async () => {
  const server = http.createServer(handler);
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const slug = process.argv[2];
  const shard = process.argv[3];
  try {
    let r = await fetch(base + '/s/' + slug + '/');
    if (r.status !== 200) throw new Error('path status ' + r.status);
    const html = await r.text();
    if (!html.includes('io.github.example/one')) throw new Error('missing identity');
    r = await fetch(base + '/details-' + shard + '?route=' + slug);
    if (r.status !== 200) throw new Error('rewrite status ' + r.status);
    if (await r.text() !== html) throw new Error('rewrite body mismatch');
    r = await fetch(base + '/s/not-real/');
    if (r.status !== 404) throw new Error('expected 404');
  } finally { await new Promise(r => server.close(r)); }
})().catch(e => { console.error(e); process.exitCode = 1; });
'''
        run = subprocess.run(['node', '-e', script, str(handler), slug, str(shard)], capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn(slug, pages)

    def test_failed_release_shape_fits_after_gzip_and_shards_with_growth_headroom(self):
        # Gzip alone would have brought run 51121711942 under the old caps, but
        # pages.bin was already 200.5 MB and would refill a single function.
        gzip_only_function = FAILED_FUNCTION_BYTES - FAILED_PAGES_JSON + FAILED_PAGES_JSON_GZ
        gzip_only_package = FAILED_PACKAGE_BYTES - FAILED_PAGES_JSON + FAILED_PAGES_JSON_GZ
        self.assertLess(gzip_only_function, MAX_FUNCTION_BYTES)
        self.assertGreater(FAILED_PAGES_BIN, 180_000_000)
        self.assertEqual(release_pipeline.DETAIL_SHARD_COUNT, 8)
        # Prefix shards of that release topped out at 33.9 MB of pages.bin.
        # A doubled catalog still leaves the largest function under half of
        # MAX_FUNCTION_BYTES, and a 4x catalog stays under the 220 MB guard.
        doubled = FAILED_LARGEST_SHARD_BIN * 2 + FAILED_PAGES_JSON_GZ
        quadrupled = FAILED_LARGEST_SHARD_BIN * 4 + FAILED_PAGES_JSON_GZ
        self.assertLess(FAILED_LARGEST_SHARD_BIN + FAILED_PAGES_JSON_GZ, MAX_FUNCTION_BYTES // 2)
        self.assertLess(doubled, MAX_FUNCTION_BYTES // 2)
        self.assertLess(quadrupled, MAX_FUNCTION_BYTES)
        self.assertLess(gzip_only_package, MAX_PACKAGE_BYTES)
        self.assertGreaterEqual(MAX_PACKAGE_BYTES, gzip_only_package + 50_000_000)
        self.assertLess(MAX_FUNCTION_BYTES, 250_000_000)
        self.assertGreater(FAILED_ROUTES, 100_000)


if __name__ == '__main__':
    unittest.main()
