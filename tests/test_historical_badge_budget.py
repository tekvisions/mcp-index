import contextlib, io, json, pathlib, re, shutil, tempfile, unittest
from registry_collect import collect
from release_pipeline import build, verify_package
from test_badge_and_report_wiring import SOURCE, record


class HistoricalBadgeBudget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = pathlib.Path(cls.temp.name)
        repo = root / "repo"
        repo.mkdir()
        for f in ["index.source.html", "packed_pages.js", "vercel.json", "style.css", "app.js"]:
            shutil.copyfile(SOURCE / f, repo / f)
        (repo / "route-history.json").write_text(json.dumps({"schema_version": 1, "routes": {}}))
        (repo / "badge").mkdir()
        cls.old = [f"org-example-old-{i}" for i in range(60)]
        for slug in cls.old + ["org-example-alpha"]:
            (repo / "badge" / (slug + ".svg")).write_text("<svg/>")
        capture = root / "capture"
        cls.out = root / "built"
        page = json.dumps({"servers": [record("org.example/alpha")], "metadata": {"count": 1}}).encode()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            collect(capture, fetch=lambda _: page, delay=0)
            cls.manifest = build(capture, cls.out, repo)
        cls.output = cls.out / ".vercel/output"
        cls.static = cls.output / "static"

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def resolve(self, path):
        routes = json.loads((self.output / "config.json").read_text())["routes"]
        for r in routes:
            if r.get("handle") == "filesystem":
                return path
            if r.get("has") or r.get("continue") or "src" not in r:
                continue
            m = re.fullmatch(r["src"], path)
            if m:
                self.assertNotIn("status", r, "existing badge URLs must keep returning 200")
                dest = r.get("dest", path)
                for i, g in enumerate(m.groups(), 1):
                    dest = dest.replace("$" + str(i), g)
                return dest
        return None

    def content(self, path):
        dest = self.resolve(path)
        p = self.static / dest.lstrip("/")
        return p.read_text() if p.is_file() else None

    def test_historical_badges_share_one_file(self):
        historical = [p for p in (self.static / "badge").rglob("*.svg")
                      if "Historical getmcpindex badge" in p.read_text()]
        self.assertEqual(len(historical), 1)
        verify_package(self.out)

    def test_every_historical_url_still_serves_the_historical_badge(self):
        for slug in self.old:
            body = self.content("/badge/" + slug + ".svg")
            self.assertIsNotNone(body, slug)
            self.assertIn("Historical getmcpindex badge", body)

    def test_current_badge_is_unchanged_and_unknown_badge_is_not_historical(self):
        current = self.content("/badge/org-example-alpha.svg")
        self.assertIsNotNone(current)
        self.assertNotIn("Historical getmcpindex badge", current)
        self.assertIsNone(self.content("/badge/org-example-never-published.svg"))
