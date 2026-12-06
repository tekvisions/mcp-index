"""Static layout rules from the 2026-12-05 live audit.

Each rule maps to a bug class Niko found on getmcpindex.com: markup that ships
with classes the stylesheet never defines, so browser defaults (bullets,
glued inline text, centred table headers) leak onto the page.
"""
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import preview_concept_d  # noqa: E402

# State hooks toggled by JS; they carry no layout of their own.
STATE_CLASSES = {"active", "on", "js"}
SIBLING_SITES = ["kymatahealth.com", "keyspoken.com", "crowlingo.org", "versemadesimple.com", "percentease.com"]


def _defined_classes(css):
    css = re.sub(r"url\([^)]*\)", "", css)
    return set(re.findall(r"\.(-?[_a-zA-Z][\w-]*)", css))


def _used_classes(html):
    html = re.sub(r"<script.*?</script>", "", html, flags=re.S)
    used = set()
    for attr in re.findall(r'class="([^"]*)"', html):
        used.update(attr.split())
    return used


class LayoutRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = preview_concept_d.build(pathlib.Path(cls.tmp.name) / "site")
        cls.css = (ROOT / "style.css").read_text()
        cls.pages = {str(p.relative_to(cls.site)): p.read_text() for p in cls.site.rglob("*.html")}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_class_in_markup_has_a_css_rule(self):
        defined = _defined_classes(self.css)
        missing = {}
        for path, html in self.pages.items():
            gap = sorted(_used_classes(html) - defined - STATE_CLASSES)
            if gap:
                missing[path] = gap
        self.assertEqual(missing, {}, "classes with no CSS rule fall back to browser defaults")

    def test_footer_links_every_sibling_site(self):
        for path, html in self.pages.items():
            foot = html[html.find("<footer"):]
            for site in SIBLING_SITES:
                self.assertRegex(foot, rf'<a [^>]*href="https://(www\.)?{re.escape(site)}', f"{path}: footer lacks a link to {site}")
            self.assertIn('href="mailto:contact@kymatalabs.com"', foot, f"{path}: footer email is not a mailto link")

    def test_footer_keeps_machine_readable_links(self):
        for path, html in self.pages.items():
            foot = html[html.find("<footer"):]
            for href in ("/llms.txt", "/sitemap.xml", "/rss.xml"):
                self.assertIn(f'href="{href}"', foot, f"{path}: footer dropped {href}")

    def test_internal_guide_links_resolve(self):
        guides = {p.split("/")[1] for p in self.pages if p.startswith("guides/") and p.count("/") == 2}
        for path, html in self.pages.items():
            for slug in re.findall(r'href="/guides/([^"/]+)/"', html):
                self.assertIn(slug, guides, f"{path}: links to missing guide /guides/{slug}/")

    def test_no_raw_iso_timestamps_in_visible_copy(self):
        for path, html in self.pages.items():
            body = re.sub(r"<(script|style|time)[^>]*>.*?</\1>", "", html, flags=re.S)
            body = re.sub(r"<[^>]+>", " ", body)
            self.assertNotRegex(body, r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", f"{path}: shows a raw ISO timestamp")


if __name__ == "__main__":
    unittest.main()
