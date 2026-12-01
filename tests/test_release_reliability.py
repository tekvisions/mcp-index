import hashlib, unittest
import verify_release
import test_reviewed_release
from publish_release import upload_failed_before_deployment


class UploadRetryRule(unittest.TestCase):
    def test_only_pre_deployment_upload_failures_qualify(self):
        err = 'Uploading [====] (122.1MB/122.1MB)\nError: FetchError: invalid json response body at https://api.vercel.com/v2/files?teamId=team_x reason: Unexpected token'
        self.assertTrue(upload_failed_before_deployment(['deploy', '--prebuilt'], '', err))
        self.assertFalse(upload_failed_before_deployment(['deploy'], '{"url":"x.vercel.app","id":"dpl_1"}', err))
        self.assertFalse(upload_failed_before_deployment(['deploy'], '', 'Error: dpl_abc build failed /v2/files'))
        self.assertFalse(upload_failed_before_deployment(['promote', 'x'], '', err))
        self.assertFalse(upload_failed_before_deployment(['deploy'], '', 'Error: rate limited'))


class SettleOnProduction(unittest.TestCase):
    def setUp(self):
        import shutil, release_pipeline
        test_reviewed_release.ReviewedRelease.setUp(self)
        for name in release_pipeline.ASSETS:
            src = test_reviewed_release.SOURCE / name
            if src.is_file():
                (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, self.repo / name)
    build = test_reviewed_release.ReviewedRelease.build
    """End-to-end: the real verifier, a real built package, an edge that serves the
    previous home page for the first reads after promotion."""
    def serve(self, stale_reads):
        import json, zlib
        root = self.out / '.vercel/output'
        func = root / 'functions/details.func'
        pages = json.loads((func / 'pages.json').read_text()); pack = (func / 'pages.bin').read_bytes(); dic = (func / 'dictionary.bin').read_bytes()
        seen = {'/': 0}; ok = {'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "frame-ancestors 'none'"}
        def fetcher(url, method):
            path = url.split('mcp.kymatalabs.com', 1)[1]
            if path.startswith('/s/'):
                slug = path[3:].strip('/')
                if slug not in pages: return 404, ok, b'nf'
                r = pages[slug]; body = zlib.decompressobj(-15, zdict=dic).decompress(pack[r['offset']:r['offset'] + r['length']])
                return 200, dict(ok, **{'X-Content-SHA256': r['sha256']}), (b'' if method == 'HEAD' else body)
            if path == '/':
                seen['/'] += 1
                if seen['/'] <= stale_reads: return 200, ok, b'<html>previous deployment</html>'
                return 200, ok, (root / 'static/index.html').read_bytes()
            f = root / 'static' / (path.lstrip('/') + ('index.html' if path.endswith('/') else ''))
            return (200, ok, f.read_bytes()) if f.is_file() else (404, ok, b'nf')
        return fetcher

    def test_production_check_waits_for_the_edge_then_passes(self):
        self.build(); slept = []
        r = verify_release.verify(self.out, 'https://mcp.kymatalabs.com', self.root / 'v1.json', fetcher=self.serve(3), delay=0, sleeper=slept.append)
        self.assertEqual(r['status'], 'passed'); self.assertEqual(slept, [verify_release.SETTLE_SECONDS] * 3)

    def test_production_check_still_fails_when_the_edge_never_switches(self):
        self.build(); slept = []
        with self.assertRaisesRegex(test_reviewed_release.ReleaseError, 'mismatch: /'):
            verify_release.verify(self.out, 'https://mcp.kymatalabs.com', self.root / 'v2.json', fetcher=self.serve(10**6), delay=0, sleeper=slept.append)
        self.assertEqual(len(slept), verify_release.SETTLE_ATTEMPTS - 1)


if __name__ == '__main__':
    unittest.main()
