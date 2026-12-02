import json, pathlib, tempfile, unittest
import indexnow_release as ix


class IndexNowReleaseTest(unittest.TestCase):
    AT = "2026-12-03T10:00:00+00:00"
    ENTRIES = [("https://getmcpindex.com/", "2026-12-03"), ("https://getmcpindex.com/s/fresh", "2026-12-03"),
               ("https://getmcpindex.com/s/edge", "2026-12-01"), ("https://getmcpindex.com/s/old", "2026-11-20"),
               ("https://getmcpindex.com/s/future", "2026-12-04"), ("https://mcp.kymatalabs.com/s/x", "2026-12-03"),
               ("https://getmcpindex.com/s/undated", "")]

    def test_only_recent_sitemap_urls_on_own_host(self):
        self.assertEqual(ix.changed_urls(self.ENTRIES, self.AT), ["https://getmcpindex.com/", "https://getmcpindex.com/s/fresh", "https://getmcpindex.com/s/edge"])

    def test_launch_submits_the_whole_sitemap(self):
        self.assertEqual(len(ix.changed_urls(self.ENTRIES, self.AT, everything=True)), 5)

    def test_reads_only_the_sitemap_so_noindex_pages_are_never_announced(self):
        with tempfile.TemporaryDirectory() as d:
            static = pathlib.Path(d)
            (static / "sitemap.xml").write_text('<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>https://getmcpindex.com/sitemap-1.xml</loc></sitemap></sitemapindex>')
            (static / "sitemap-1.xml").write_text('<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://getmcpindex.com/s/a</loc><lastmod>2026-12-03</lastmod></url></urlset>')
            self.assertEqual(ix.sitemap_entries(static), [("https://getmcpindex.com/s/a", "2026-12-03")])

    def test_batch_is_capped(self):
        many = [(f"https://getmcpindex.com/s/s{i}", "2026-12-03") for i in range(ix.MAX_URLS + 50)]
        self.assertEqual(len(ix.changed_urls(many, self.AT)), ix.MAX_URLS)

    def test_payload_names_shipped_key_file(self):
        seen = {}
        class Resp:
            status = 202
            def __enter__(self): return self
            def __exit__(self, *a): return False
        def opener(req, timeout):
            seen.update(json.loads(req.data)); return Resp()
        self.assertEqual(ix.submit(["https://getmcpindex.com/"], opener), 202)
        self.assertEqual(seen["keyLocation"], f"https://getmcpindex.com/{ix.KEY}.txt")
        self.assertEqual(seen["host"], "getmcpindex.com")
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertEqual((root / f"{ix.KEY}.txt").read_text().strip(), ix.KEY)

    def test_launch_hold_blocks_submission(self):
        import sys
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            static = pathlib.Path(d) / ".vercel/output/static"; static.mkdir(parents=True)
            (static / "data.json").write_text(json.dumps({"generated_at": self.AT}))
            (static / "sitemap.xml").write_text('<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://getmcpindex.com/</loc><lastmod>2026-12-03</lastmod></url></urlset>')
            (static / f"{ix.KEY}.txt").write_text(ix.KEY)
            hold = pathlib.Path(d) / "LAUNCH_HOLD"; hold.write_text("x")
            with mock.patch.object(ix, "HOLD", hold), mock.patch.object(ix, "submit") as sub, \
                 mock.patch.object(sys, "argv", ["x", "--package", d]):
                ix.main()
                sub.assert_not_called()
                hold.unlink(); ix.main()
                sub.assert_called_once()


if __name__ == "__main__":
    unittest.main()
