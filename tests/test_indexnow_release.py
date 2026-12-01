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
        self.assertEqual(urls, ["https://mcp.kymatalabs.com/", "https://mcp.kymatalabs.com/s/fresh", "https://mcp.kymatalabs.com/s/edge"])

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
        self.assertEqual(ix.submit(["https://mcp.kymatalabs.com/"], opener), 202)
        self.assertEqual(seen["keyLocation"], f"https://mcp.kymatalabs.com/{ix.KEY}.txt")
        self.assertEqual(seen["host"], "mcp.kymatalabs.com")
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertEqual((root / f"{ix.KEY}.txt").read_text().strip(), ix.KEY)


if __name__ == "__main__":
    unittest.main()
