"""The release package ships the API catalog once and stays under the upload cap.

The failed production build (Actions run 47248329269) wrote the same 17,993,046-byte
catalog into three functions and landed at 247,404,533 bytes, over the 220,000,000 cap.
"""
import contextlib, datetime, gzip, hashlib, io, json, pathlib, shutil, subprocess, tempfile, unittest
from unittest import mock
from registry_collect import collect, OFFICIAL
import release_pipeline
from release_pipeline import ReleaseError, _ship_api, build

SOURCE = pathlib.Path(__file__).resolve().parents[1]
FAILED_PACKAGE_BYTES = 247_404_533
FAILED_CATALOG_BYTES = 17_993_046
# Room under the cap after that release's non-catalog bytes are added back.
MIN_HEADROOM_BYTES = 20_000_000
RECENT = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).isoformat().replace('+00:00', 'Z')


def representative_servers(target=FAILED_CATALOG_BYTES):
    """Enough distinct rows that the slim catalog is at least the failed release's copy."""
    servers = []
    raw = 0
    i = 0
    while raw < target:
        token = hashlib.sha256(f'{i}-catalog'.encode()).hexdigest()
        desc = (f'Server {i} exposes tools for workflow {token} and service {token[::-1]} ' * 3)[:240]
        servers.append({
            'slug': f'server-{i}', 'name': f'com.example/server-{i}', 'title': f'Server {i}',
            'description': desc, 'category': 'Docs', 'transport': 'Remote' if i % 3 == 0 else 'Local',
            'npm_weekly': (i * 17) % 50000, 'pkg_ids': {} if i % 3 == 0 else {'npm': f'@scope/pkg-{i}'},
            'remotes': [{'url': f'https://mcp.example.com/{i}/mcp'}] if i % 3 == 0 else [],
        })
        # separators match _ship_api; 180 is a lower bound so the loop cannot stop early.
        raw += 180 + len(desc)
        i += 1
    return servers


class ApiPackage(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name); self.repo = self.root / 'repo'; self.repo.mkdir()
        self.capture = self.root / 'capture'; self.out = self.root / 'built'
        page = json.dumps({'servers': [{'server': {'name': 'org.example/current', 'title': 'Current', 'description': 'Publisher declaration', 'version': '1.0.0', 'packages': [{'registryType': 'npm', 'identifier': '@example/current'}]}, '_meta': {OFFICIAL: {'isLatest': True, 'status': 'active', 'publishedAt': RECENT, 'updatedAt': RECENT}}}], 'metadata': {'count': 1}}).encode()
        with contextlib.redirect_stdout(io.StringIO()):
            collect(self.capture, fetch=lambda _: page, delay=0)
        for name in ('index.source.html', 'packed_pages.js', 'vercel.json', 'style.css', 'app.js'):
            shutil.copyfile(SOURCE / name, self.repo / name)
        (self.repo / 'route-history.json').write_text(json.dumps({'schema_version': 1, 'routes': {'original-current': {'name': 'org.example/current', 'title': 'Current'}}}))

    def build(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return build(self.capture, self.out, self.repo)

    def test_built_package_ships_one_catalog_and_stays_under_the_cap_with_headroom(self):
        manifest = self.build()
        output = self.out / '.vercel/output'
        catalogs = [p for p in output.rglob('*') if p.is_file() and p.name.startswith('catalog.json')]
        self.assertEqual(len(catalogs), 1, [str(p.relative_to(output)) for p in catalogs])
        self.assertIn(catalogs[0].name, ('catalog.json', 'catalog.json.gz'))
        routes = json.loads((output / 'config.json').read_text())['routes']
        api = [r for r in routes if r.get('src') in ('/api/search', '/api/ai/stack', '/api/ai/config')]
        self.assertEqual({r['src'] for r in api}, {'/api/search', '/api/ai/stack', '/api/ai/config'})
        self.assertEqual({r['dest'].split('?', 1)[0] for r in api}, {'/api'})
        ship = self.root / 'representative'
        _ship_api(ship, representative_servers())
        shipped = [p for p in ship.rglob('*') if p.is_file() and p.name.startswith('catalog.json')]
        self.assertEqual(len(shipped), 1, [str(p.relative_to(ship)) for p in shipped])
        payload = shipped[0].read_bytes()
        raw = gzip.decompress(payload) if shipped[0].name.endswith('.gz') else payload
        self.assertGreaterEqual(len(raw), FAILED_CATALOG_BYTES)
        self.assertLessEqual(shipped[0].stat().st_size, len(raw))
        rest = FAILED_PACKAGE_BYTES - 3 * FAILED_CATALOG_BYTES
        modeled = rest + sum(p.stat().st_size for p in ship.rglob('*') if p.is_file())
        cap = release_pipeline.MAX_PACKAGE_BYTES
        self.assertLess(modeled, cap)
        self.assertLess(modeled, cap - MIN_HEADROOM_BYTES, f'modeled package {modeled} is within {MIN_HEADROOM_BYTES} bytes of {cap}')
        self.assertLess(sum(x['bytes'] for x in manifest['files']), cap - MIN_HEADROOM_BYTES)

    def test_each_shipped_route_matches_its_handler(self):
        self.build()
        func = self.out / '.vercel/output/functions/api.func'
        self.assertTrue((func / 'index.js').is_file(), 'one function should serve /api/search, /api/ai/stack and /api/ai/config')
        script = SOURCE / 'tests/api-function.test.cjs'
        run = subprocess.run(['node', str(script), str(func)], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_cap_fits_the_measured_promote(self):
        # Actions run 47252230312 measured 137,270,669 function bytes. Run 47630691867
        # (2026-12-06) overflowed the 150 MB packing headroom (MAX_FUNCTION_BYTES - 10 MB)
        # while writing extended detail pages. 220 MB stays 30 MB under Vercel's 250 MB
        # uncompressed Node.js function limit.
        # Run 51121711942 measured 304,044,831 package bytes before gzip+shards.
        # After that release's 23,149,527-byte index gzips to 7,402,490, the
        # package is 288,297,794. 400 MB leaves catalog-growth headroom; Vercel
        # has no total build-output cap while each function stays under 250 MB.
        self.assertEqual(release_pipeline.MAX_PACKAGE_BYTES, 400_000_000)
        self.assertEqual(release_pipeline.MAX_FUNCTION_BYTES, 220_000_000)
        self.assertLess(232_384_367, release_pipeline.MAX_PACKAGE_BYTES - 50_000_000)
        self.assertLess(288_297_794, release_pipeline.MAX_PACKAGE_BYTES - 50_000_000)
        self.assertLess(137_270_669, release_pipeline.MAX_FUNCTION_BYTES)
        self.assertLess(release_pipeline.MAX_FUNCTION_BYTES, 250_000_000)

    def test_budget_error_prints_actual_against_each_cap(self):
        with mock.patch.object(release_pipeline, 'MAX_PACKAGE_BYTES', 1), self.assertRaises(ReleaseError) as caught:
            self.build()
        msg = str(caught.exception)
        self.assertIn('bytes ', msg)
        self.assertRegex(msg, r'bytes \d+ > 1\b')
        self.assertRegex(msg, rf'files \d+ <= {release_pipeline.MAX_FILES}\b')
        self.assertRegex(msg, rf'function bytes \d+ <= {release_pipeline.MAX_FUNCTION_BYTES}\b')
        self.assertIn('largest:', msg)
        listed = msg.split('largest: ', 1)[1].split(', ')
        self.assertEqual(len(listed), 5)
        parsed = [(int(part.rsplit(' ', 1)[1].strip('()')), part.rsplit(' ', 1)[0]) for part in listed]
        self.assertEqual([size for size, _ in parsed], sorted((size for size, _ in parsed), reverse=True))
        output = self.out / '.vercel/output'
        on_disk = sorted(((p.stat().st_size, str(p.relative_to(output))) for p in output.rglob('*') if p.is_file()), reverse=True)
        self.assertEqual([(path, size) for size, path in parsed], [(path, size) for size, path in on_disk[:5]])


if __name__ == '__main__':
    unittest.main()
