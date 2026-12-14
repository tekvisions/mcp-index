"""The release verifier must read a reviewed 301 (status and Location) instead of raising on it.

The Dec 13, 2026 release of PR #71 failed in candidate verification with
"Unexpected release redirect" because the default fetcher refuses every redirect.
Normal pages must still treat any redirect as a failure.
"""
import http.server, pathlib, sys, threading, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import verify_release
from release_pipeline import ReleaseError


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/s/old'):
            self.send_response(301); self.send_header('Location', 'https://getmcpindex.com/s/new'); self.end_headers()
        else:
            self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
    do_HEAD = do_GET
    def log_message(self, *a):
        pass


class RedirectFetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        cls.base = 'http://127.0.0.1:%d' % cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_redirect_reader_returns_301_and_location(self):
        for method in ('GET', 'HEAD'):
            code, headers, _ = verify_release.fetch_redirect(self.base + '/s/old/', method)
            self.assertEqual(code, 301)
            self.assertEqual({k.lower(): v for k, v in headers.items()}.get('location'), 'https://getmcpindex.com/s/new')
        code, _, body = verify_release.fetch_redirect(self.base + '/s/new', 'GET')
        self.assertEqual((code, body), (200, b'ok'))

    def test_default_fetcher_still_refuses_redirects(self):
        with self.assertRaisesRegex(ReleaseError, 'Unexpected release redirect'):
            verify_release.fetch(self.base + '/s/old/', 'GET')


if __name__ == '__main__':
    unittest.main()
