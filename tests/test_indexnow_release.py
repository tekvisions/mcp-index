import json, pathlib, tempfile, unittest
import indexnow_release as ix


class IndexNowReleaseTest(unittest.TestCase):
    def data(self):
        return {"generated_at": "2026-12-01T10:00:00+00:00", "servers": [
            {"slug": "fresh", "updated_at": "2026-12-01T09:00:00Z"},
            {"slug": "edge", "updated_at": "2026-11-29T10:00:00Z"},
            {"slug": "old", "updated_at": "2026-11-20T10:00:00Z"},
            {"slug": "future", "updated_at": "2026-12-02T10:00:00Z"},
            {"slug": "undated"}]}

    def test_only_home_and_recently_updated_servers_on_own_host(self):
        urls = ix.changed_urls(self.data())
        self.assertEqual(urls, ["https://getmcpindex.com/", "https://getmcpindex.com/s/fresh", "https://getmcpindex.com/s/edge"])

    def test_batch_is_capped(self):
        d = {"generated_at": "2026-12-01T10:00:00+00:00", "servers": [{"slug": f"s{i}", "updated_at": "2026-12-01T09:00:00Z"} for i in range(ix.MAX_URLS + 50)]}
        self.assertEqual(len(ix.changed_urls(d)), ix.MAX_URLS)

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
            (static / "data.json").write_text(json.dumps(self.data()))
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
