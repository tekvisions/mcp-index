"""Niko's rule: at most 100 IndexNow URLs per site per day, and only pages whose content changed.
Before this, every promoted release announced every sitemap URL with a 48h lastmod (5,346 on 2026-12-07)."""
import json, pathlib, sys, tempfile, unittest
from unittest import mock
import indexnow_release as ix

S = "https://getmcpindex.com"


class Select(unittest.TestCase):
    def test_daily_cap_is_100(self):
        self.assertEqual(ix.DAILY_CAP, 100)
        urls = [f"{S}/s/x{i}" for i in range(500)]
        picked = ix.select(urls, {}, {u: "h" for u in urls}, "2026-12-08")
        self.assertEqual(len(picked), 100)

    def test_unchanged_content_is_never_resent(self):
        urls = [f"{S}/servers/a/", f"{S}/s/b"]
        state = {f"{S}/servers/a/": {"h": "same", "d": "2026-12-07"}, f"{S}/s/b": {"h": "old", "d": "2026-12-07"}}
        self.assertEqual(ix.select(urls, state, {f"{S}/servers/a/": "same", f"{S}/s/b": "new"}, "2026-12-08"), [f"{S}/s/b"])

    def test_hubs_before_servers_before_catalog_and_never_sent_first(self):
        urls = [f"{S}/catalog/2/", f"{S}/s/z", f"{S}/about/", f"{S}/servers/playwright/", f"{S}/", f"{S}/category/databases/", f"{S}/s/sent"]
        state = {f"{S}/s/sent": {"h": "old", "d": "2026-12-01"}}
        order = ix.select(urls, state, {u: "new" for u in urls}, "2026-12-08", cap=10)
        self.assertEqual(order[:3], [f"{S}/", f"{S}/servers/playwright/", f"{S}/category/databases/"])
        self.assertLess(order.index(f"{S}/s/z"), order.index(f"{S}/s/sent"))
        self.assertEqual(order[-2:], [f"{S}/about/", f"{S}/catalog/2/"])

    def test_queue_rotates_over_days(self):
        urls = [f"{S}/s/x{i:03d}" for i in range(250)]
        h = {u: "v1" for u in urls}
        state, sent = {}, []
        for day in ("2026-12-08", "2026-12-09", "2026-12-10"):
            picked = ix.select(urls, state, h, day)
            ix.record(state, picked, h, day)
            sent += picked
        self.assertEqual(len(sent), 250)
        self.assertEqual(len(set(sent)), 250)
        self.assertEqual(ix.select(urls, state, h, "2026-12-11"), [])

    def test_second_run_same_day_sends_nothing_new_beyond_cap(self):
        urls = [f"{S}/s/x{i}" for i in range(150)]
        h = {u: "v" for u in urls}
        state = {}
        ix.record(state, ix.select(urls, state, h, "2026-12-08"), h, "2026-12-08")
        self.assertEqual(ix.select(urls, state, h, "2026-12-08"), [])


class Hashes(unittest.TestCase):
    def test_static_files_and_packed_detail_pages(self):
        with tempfile.TemporaryDirectory() as d:
            out = pathlib.Path(d) / ".vercel/output"
            static = out / "static"; (static / "servers/pw").mkdir(parents=True)
            (static / "index.html").write_text("home"); (static / "servers/pw/index.html").write_text("hub")
            func = out / "functions/details.func"; func.mkdir(parents=True)
            (func / "pages.json").write_text(json.dumps({"abc": {"sha256": "deadbeef"}}))
            h = ix.content_hashes(pathlib.Path(d), [f"{S}/", f"{S}/servers/pw/", f"{S}/s/abc", f"{S}/s/missing"])
            self.assertEqual(h[f"{S}/s/abc"], "deadbeef")
            self.assertEqual(len(h[f"{S}/"]), 64)
            self.assertNotEqual(h[f"{S}/"], h[f"{S}/servers/pw/"])
            self.assertNotIn(f"{S}/s/missing", h)


class MainWritesState(unittest.TestCase):
    AT = "2026-12-08T10:00:00+00:00"

    def test_main_submits_at_most_100_and_persists_state(self):
        with tempfile.TemporaryDirectory() as d:
            static = pathlib.Path(d) / ".vercel/output/static"; static.mkdir(parents=True)
            (static / "data.json").write_text(json.dumps({"generated_at": self.AT}))
            urls = "".join(f"<url><loc>{S}/s/x{i}</loc><lastmod>2026-12-08</lastmod></url>" for i in range(300))
            (static / "sitemap.xml").write_text(f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
            (static / f"{ix.KEY}.txt").write_text(ix.KEY)
            func = pathlib.Path(d) / ".vercel/output/functions/details.func"; func.mkdir(parents=True)
            (func / "pages.json").write_text(json.dumps({f"x{i}": {"sha256": f"h{i}"} for i in range(300)}))
            state_file = pathlib.Path(d) / "state.json"
            with mock.patch.object(ix, "HOLD", pathlib.Path(d) / "nohold"), mock.patch.object(ix, "submit", return_value=200) as sub, \
                 mock.patch.object(sys, "argv", ["x", "--package", d, "--state", str(state_file)]):
                ix.main()
                self.assertEqual(len(sub.call_args[0][0]), 100)
                self.assertEqual(len(json.loads(state_file.read_text())), 100)
                ix.main()  # same day again: the day's 100 are used up, nothing more goes out
                self.assertEqual(sub.call_count, 1)
                self.assertEqual(len(json.loads(state_file.read_text())), 100)

    def test_failed_submission_is_not_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            static = pathlib.Path(d) / ".vercel/output/static"; static.mkdir(parents=True)
            (static / "data.json").write_text(json.dumps({"generated_at": self.AT}))
            (static / "sitemap.xml").write_text(f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{S}/</loc><lastmod>2026-12-08</lastmod></url></urlset>')
            (static / "index.html").write_text("home")
            (static / f"{ix.KEY}.txt").write_text(ix.KEY)
            state_file = pathlib.Path(d) / "state.json"
            with mock.patch.object(ix, "HOLD", pathlib.Path(d) / "nohold"), mock.patch.object(ix, "submit", return_value=500), \
                 mock.patch.object(sys, "argv", ["x", "--package", d, "--state", str(state_file)]):
                ix.main()
            self.assertFalse(state_file.exists() and json.loads(state_file.read_text()))


class Workflow(unittest.TestCase):
    def test_update_workflow_keeps_queue_state_between_runs(self):
        wf = (pathlib.Path(__file__).resolve().parents[1] / ".github/workflows/update.yml").read_text()
        self.assertIn("python indexnow_release.py --package .release/candidate --state .indexnow-state.json", wf)
        self.assertIn("path: .indexnow-state.json", wf)
        self.assertIn("key: indexnow-${{ github.run_id }}", wf)


if __name__ == "__main__":
    unittest.main()
