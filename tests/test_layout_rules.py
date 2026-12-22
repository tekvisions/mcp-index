"""Static layout rules from the 2026-12-05 live audit.

Each rule maps to a bug class Niko found on getmcpindex.com: markup that ships
with classes the stylesheet never defines, so browser defaults (bullets,
glued inline text, centred table headers) leak onto the page.

Runs against the fixture preview build. Set LAYOUT_SITE=/path/to/built/site to
run the same rules against a full real-data build.
"""
import json, os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import intent_pages  # noqa: E402
import guides  # noqa: E402
import preview_concept_d  # noqa: E402

# State hooks toggled by JS; they carry no layout of their own.
STATE_CLASSES = {"active", "on", "js", "gone", "done", "late", "top"}
SIBLING_SITES = ["kymatahealth.com", "keyspoken.com", "crowlingo.org", "versemadesimple.com", "percentease.com"]
FOOTER_DATA_LINKS = ["/llms.txt", "/llms-full.txt", "/feed.json", "/rss.xml", "/sitemap.xml"]
# Files the release pipeline publishes that the page generators do not write.
STATIC_FILES = {"/llms.txt", "/llms-full.txt", "/feed.json", "/rss.xml", "/sitemap.xml", "/stats.json", "/data.json",
                "/ai.json", "/ai.txt", "/openapi.yaml", "/robots.txt", "/snapshot.json", "/privacy.html", "/favicon.svg", "/favicon.ico", "/.well-known/ai.json",
                "/og.png", "/ads.txt", "/api/search", "/api/ai/stack", "/api/ai/config"}
MAX_PAGES_PER_SECTION = 40


def _defined_classes(css):
    css = re.sub(r"url\([^)]*\)", "", css)
    return set(re.findall(r"\.(-?[_a-zA-Z][\w-]*)", css))


def _used_classes(html):
    html = re.sub(r"<script.*?</script>", "", html, flags=re.S)
    used = set()
    for attr in re.findall(r'class="([^"]*)"', html):
        used.update(attr.split())
    return used


def _visible_text(html):
    """Copy a reader sees as prose. <pre> blocks are verbatim file previews (ai.json, feeds), not copy."""
    body = re.sub(r"<(script|style|time|pre)[^>]*>.*?</\1>", "", html, flags=re.S)
    body = re.sub(r'<[^>]+ hidden[^>]*>.*?</[a-z]+>', "", body, flags=re.S)
    return re.sub(r"<[^>]+>", " ", body)


def _load(site):
    pages, per = {}, {}
    for p in sorted(site.rglob("*.html")):
        rel = str(p.relative_to(site))
        sec = rel.split("/")[0] if "/" in rel else ""
        per[sec] = per.get(sec, 0) + 1
        if sec and per[sec] > MAX_PAGES_PER_SECTION:
            continue
        pages[rel] = p.read_text()
    return pages


class LayoutRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        env = os.environ.get("LAYOUT_SITE")
        cls.site = pathlib.Path(env) if env else preview_concept_d.build(pathlib.Path(cls.tmp.name) / "site")
        css = cls.site / "style.css"
        cls.css = (css if css.exists() else ROOT / "style.css").read_text()
        cls.pages = _load(cls.site)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_no_wall_of_bullets_in_main(self):
        """A bare <ul> of more than six items is a wall of text; long lists become cards, definition rows or chips."""
        bad = []
        for rel, html in self.pages.items():
            main = re.search(r"<main.*?</main>", html, flags=re.S)
            if not main:
                continue
            for m in re.finditer(r"<ul>(.*?)</ul>", main.group(0), flags=re.S):
                n = len(re.findall(r"<li[ >]", m.group(1)))
                if n > 6:
                    bad.append(f"{rel}: bare <ul> with {n} items")
        self.assertEqual(bad, [])

    def test_no_developer_text_in_visitor_copy(self):
        """Environment variable names and setup notes are for the people who run the site, never for visitors."""
        bad = []
        for rel, html in self.pages.items():
            text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.S)
            text = re.sub(r"<[^>]+>", " ", text)
            if re.search(r"[A-Z]{3,}_API_KEY|Set [A-Z_]+ to ", text):
                bad.append(rel)
        self.assertEqual(bad, [])

    def test_ai_page_uses_the_trust_layout_and_designed_cards(self):
        html = self.pages["ai/index.html"]
        for needle in ('class="tp-hero"', 'class="tp-toc"', 'class="ai-feats ai-wide"', 'class="ai-defs ai-wide"', 'class="tp-links ai-wide"', 'class="ai-previews ai-wide"'):
            self.assertIn(needle, html)
        self.assertGreaterEqual(html.count('class="d-card tp-sec"'), 11)
        for gone in ('class="ai-sec"', 'class="ai-toc"', 'class="fold"'):
            self.assertNotIn(gone, html)
        self.assertEqual(html.count('class="lede"'), 1, "the page states its lede once")

    def test_server_pages_write_dates_for_people(self):
        """Prose says "Dec 2", never 2026-12-02 (which also breaks across lines at its hyphens)."""
        bad = []
        for rel, html in self.pages.items():
            if not rel.startswith("s/"):
                continue
            body = re.search(r"<main.*?</main>", html, flags=re.S)
            main = re.sub(r'<p class="faq-a">.*?</p>', "", body.group(0), flags=re.S) if body else ""  # FAQ answers keep ISO dates for machines
            text = _visible_text(main)
            for m in re.findall(r"\b20\d\d-\d\d-\d\d\b", text):
                bad.append(f"{rel}: {m}")
        self.assertEqual(bad[:5], [])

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
            for href in FOOTER_DATA_LINKS:
                self.assertIn(f'href="{href}"', foot, f"{path}: footer dropped {href}")

    def test_in_page_anchor_links_land_on_an_id(self):
        bad = []
        for path, html in self.pages.items():
            ids = set(re.findall(r'\bid="([^"]+)"', html))
            for frag in re.findall(r'href="#([^"]+)"', html):
                if frag not in ids:
                    bad.append(f"{path} -> #{frag}")
        self.assertEqual(sorted(set(bad)), [], "contents links point at ids the page does not have")

    def test_headings_sit_inside_the_prose_block_that_styles_them(self):
        # a stray </div> had closed .prose so later h2s rendered unstyled and touching their text
        bad = []
        for path, html in self.pages.items():
            if "<article" not in html:
                continue
            art = html[html.find("<article"):html.find("</article>")]
            depth_prose = re.sub(r'<pre.*?</pre>', '', art, flags=re.S)
            for m in re.finditer(r'<h2>', depth_prose):
                before = depth_prose[:m.start()]
                if before.count('<div class="prose"') <= before.count('</div>') - (before.count('<div') - before.count('<div class="prose"')):
                    bad.append(f"{path}: h2 at {m.start()} is outside .prose")
        self.assertEqual(bad, [])

    def test_internal_links_resolve(self):
        sections = {}
        for p in self.site.rglob("index.html"):
            rel = "/" + str(p.parent.relative_to(self.site)).strip(".") + "/"
            sections[rel.replace("//", "/")] = True
        # A Vercel build serves /s/<slug> from sharded detail functions, not from static files.
        details = set()
        functions = self.site.parent / "functions"
        if functions.is_dir():
            from release_pipeline import load_pages, ReleaseError
            try:
                details = set(load_pages(self.site.parent))
            except ReleaseError:
                details = set()
        bad = set()
        for path, html in self.pages.items():
            for href in re.findall(r'href="(/[^"#?]*)', html):
                if href in STATIC_FILES or href.startswith(("/fonts/", "/badge/", "/.well-known/", "/og")):
                    continue
                if href.startswith(("/s/", "/catalog/")) and not os.environ.get("LAYOUT_SITE"):
                    continue  # fixture build writes only a few detail and catalog pages
                if href.startswith("/s/") and href[3:].strip("/") in details:
                    continue
                if href.endswith("/") and href not in sections:
                    bad.add(f"{path} -> {href}")
                elif not href.endswith("/") and not (self.site / href.lstrip("/")).exists():
                    bad.add(f"{path} -> {href}")
        self.assertEqual(sorted(bad), [], "internal links point at pages the build does not write")

    def test_app_hub_guide_slugs_exist(self):
        guide_slugs = {c["slug"] for c in guides.CLIENTS}
        for slug, *_ in intent_pages.APPS:
            self.assertIn(intent_pages.guide_slug(slug), guide_slugs, f"/{slug}/ links to a guide that does not exist")

    def test_no_raw_iso_timestamps_in_visible_copy(self):
        for path, html in self.pages.items():
            self.assertNotRegex(_visible_text(html), r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", f"{path}: shows a raw ISO timestamp")

    def test_best_rows_link_to_server_pages(self):
        html = self.pages["best-mcp-servers/index.html"]
        rows = re.findall(r'<div class="rank">(.*?)</div><div class="r">', html, flags=re.S)
        self.assertTrue(rows, "best page has no rank rows")
        for row in rows:
            self.assertRegex(row, r'<a [^>]*href="/s/[^"]+"', "a ranked server row has no link to its server page")

    def test_best_has_no_stray_unit_fragment(self):
        text = _visible_text(self.pages["best-mcp-servers/index.html"])
        self.assertNotRegex(text, r"(?<![\d,])\s+npm / week\.", "stray 'npm / week.' fragment after the ranking")

    def test_numbers_are_not_glued_to_labels_in_markup(self):
        # Label text immediately followed by a count element with no space or gap rule.
        pat = re.compile(r'>([^<\s][^<]*[A-Za-z)])<span class="n">')
        for path, html in self.pages.items():
            for m in pat.finditer(html):
                self.assertRegex(self.css, r"\.chip\{[^}]*gap:", f"{path}: '{m.group(1)}' glued to its count")


if __name__ == "__main__":
    unittest.main()


class TabularNumsOnlyOnNumbersTest(unittest.TestCase):
    def test_tabular_figures_are_not_set_on_whole_tables_or_text(self):
        # Tabular figures give the comma a full figure width, so "Active, updated"
        # reads as "Active , updated". Only number selectors may turn them on.
        css = (ROOT / "style.css").read_text()
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*tabular-nums[^{}]*)\}", css):
            for s in sel.split(","):
                s = s.strip()
                self.assertNotRegex(s, r"^(table|td|th|p|li|main|body)(\.[\w-]+)*$", f"{s}: tabular-nums on prose-bearing element")
