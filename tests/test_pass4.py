"""Pass 4: the license shows once on a server page (in Trust & access), and AI-app hub headings match what the cards show."""
import copy, html, pathlib, re, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import build_data, intent_pages, preview_concept_d  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
from test_concept_d_bodies import _data  # noqa: E402


def details(data):
    for x in data["servers"]:
        x["index_tier"] = True
    pages = {}
    build_data.generate_details(data, force_index=True, page_sink=lambda slug, body: pages.__setitem__(slug, body.decode()))
    return {k: html.unescape(v) for k, v in pages.items()}


class LicenseOnce(unittest.TestCase):
    def test_license_shows_once_in_trust_and_access(self):
        page = details(_data())["io-github-microsoft-playwright-mcp"]
        self.assertEqual(page.count("<dt>License</dt>"), 1)
        maint = re.search(r'<section[^>]*class="[^"]*\bmaint\b.*?</section>', page, re.S)
        self.assertIsNotNone(maint, "no Maintenance signals section")
        maint = maint.group(0)
        self.assertNotIn("License", maint)
        i = page.index("Trust & access")
        self.assertIn("<dt>License</dt><dd>Apache-2.0</dd>", page[i:page.index("</dl>", i)])

    def test_no_license_found_still_reported_once_in_trust(self):
        data = _data()
        data["servers"][0]["github"]["license"] = None  # GitHub found no license
        page = details(data)["io-github-microsoft-playwright-mcp"]
        self.assertEqual(page.count("None detected by GitHub"), 1)
        i = page.index("Trust & access")
        self.assertIn("None detected by GitHub", page[i:page.index("</dl>", i)])

    def test_never_fetched_license_is_not_invented(self):
        data = _data()
        del data["servers"][0]["github"]["license"]
        page = details(data)["io-github-microsoft-playwright-mcp"]
        self.assertNotIn("<dt>License</dt>", page)
        self.assertNotIn("None detected by GitHub", page)


class HubHeadings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = preview_concept_d.build(pathlib.Path(cls.tmp.name) / "site")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_ai_app_hub_headings_say_ready_to_paste(self):
        hubs = [slug for slug, *_ in intent_pages.APPS]
        self.assertGreaterEqual(len(hubs), 5)
        for slug in hubs:
            p = self.site / slug / "index.html"
            if not p.exists():
                continue
            t = p.read_text()
            if "Most installed" not in t:
                continue
            self.assertNotRegex(t, r"<h2>Most installed with an? [^<]* line</h2>", slug)
            self.assertIn("<h2>Most installed, ready to paste</h2>", t, slug)


if __name__ == "__main__":
    unittest.main()
