"""Pass 3 review of mobile and /chatgpt/: no controls that do nothing, no empty sections, no UI path passed off as a command."""
import json, os, pathlib, re, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import preview_concept_d  # noqa: E402


def visible(html):
    return re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.S))


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = preview_concept_d.build(pathlib.Path(cls.tmp.name) / "site")
        cls.guides = sorted(cls.site.glob("guides/add-mcp-server-to-*/index.html"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page(self, rel):
        return (self.site / rel).read_text()

    def test_guides_show_the_questions_their_schema_promises(self):
        self.assertTrue(self.guides)
        for p in self.guides:
            t = p.read_text()
            qs = re.findall(r'"@type":\s*"Question",\s*"name":\s*"((?:[^"\\]|\\.)*)"', t)
            self.assertTrue(qs, p.parent.name)
            faq = re.search(r'<div class="faq"[^>]*>(.*?)</div></div>', t, flags=re.S)
            self.assertTrue(faq and "<summary" in faq.group(1), f"{p.parent.name}: Questions section is empty")
            shown = visible(faq.group(1))
            for q in qs:
                self.assertIn(json.loads(f'"{q}"'), re.sub(r"\s+", " ", shown), f"{p.parent.name}: question in schema but not on the page")

    def test_guide_toc_links_go_somewhere(self):
        for p in self.guides:
            t = p.read_text()
            toc = re.search(r'<div class="toc"[^>]*>(.*?)</div>', t, flags=re.S).group(1)
            links = re.findall(r"<a\b([^>]*)>", toc)
            self.assertGreaterEqual(len(links), 5)
            for attrs in links:
                m = re.search(r'href="#([^"]+)"', attrs)
                self.assertTrue(m, f"{p.parent.name}: TOC entry without a link")
                self.assertIn(f'id="{m.group(1)}"', t, f"{p.parent.name}: TOC target #{m.group(1)} missing")

    def test_other_ai_apps_are_links(self):
        for p in self.guides:
            t = p.read_text()
            box = t[t.index("<b>Other AI apps</b>"):]
            box = box[:box.index("</aside>")]
            self.assertNotIn('<span class="pill', box.replace('aria-current="page"', ""), f"{p.parent.name}: a pill that looks clickable is not a link")
            self.assertGreaterEqual(len(re.findall(r'<a class="pill ai[^"]*" href="/guides/', box)), 5)

    def test_best_page_has_no_fake_filter_pills(self):
        t = self.page("best-mcp-servers/index.html")
        self.assertNotRegex(t, r'<span class="pill')
        for app in ("claude-code", "cursor", "codex", "chatgpt", "gemini"):
            self.assertIn(f'<a class="pill ai" href="/{app}/">', t)

    def test_guide_check_date_is_written_once(self):
        for p in self.guides:
            self.assertNotRegex(visible(p.read_text()), r"20\d\d-\d\d-\d\d \(", p.parent.name)

    def test_chatgpt_hub_does_not_pass_a_ui_path_off_as_a_command(self):
        t = self.page("chatgpt/index.html")
        self.assertIn("<b>Add any server in ChatGPT</b>", t)
        self.assertNotIn("Add any server in one line", t)
        cards = t[t.index("Most installed with a ChatGPT line"):]
        cards = cards[:cards.index('id="faq"')]
        self.assertNotIn("Settings → MCP servers → Add server", cards, "every server card repeats the same menu path")
        self.assertRegex(cards, r"Name: [a-z0-9-]+")
        self.assertIn("Settings → MCP servers → Add server", t)  # still said once in the hero
        self.assertIn("margin-left:auto", re.search(r'<span class="n muted"[^>]*>[\d,]+/wk', cards).group(0), "install count floats left when the badges wrap")


if __name__ == "__main__":
    unittest.main()
