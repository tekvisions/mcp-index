"""Dec 6 AI-surface audit: every page announces the machine-readable files, and /favicon.ico exists.

The home page linked /llms.txt in its head; every other page (10,000+ URLs) did not, and /favicon.ico was a 404 while
percentease, bmicalcnow, calcmycompound and kymatahealth all serve one.
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import release_pipeline  # noqa: E402
import shell  # noqa: E402


class AiSurfaces(unittest.TestCase):
    def test_shared_head_announces_llms_txt_and_ai_json(self):
        head = shell.head()
        self.assertIn('<link rel="alternate" type="text/plain" title="LLM-readable summary" href="/llms.txt">', head)
        self.assertIn('<link rel="alternate" type="application/json" title="Machine-readable site summary" href="/.well-known/ai.json">', head)

    def test_shared_head_links_the_ico_fallback(self):
        self.assertIn('<link rel="icon" href="/favicon.ico" sizes="48x48">', shell.head())

    def test_favicon_ico_ships(self):
        ico = ROOT / "favicon.ico"
        self.assertTrue(ico.exists())
        data = ico.read_bytes()
        self.assertEqual(data[:4], b"\x00\x00\x01\x00", "ICO header")
        self.assertIn("favicon.ico", release_pipeline.ASSETS)


class HomeHead(unittest.TestCase):
    def test_home_source_leaves_the_llms_link_to_the_shared_head(self):
        home = (ROOT / "index.source.html").read_text()
        self.assertIn("<!--shell:head-->", home)
        self.assertNotIn('href="/llms.txt"', home)


if __name__ == "__main__":
    unittest.main()
