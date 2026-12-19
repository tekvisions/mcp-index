"""R29 social cards and R4 brand-once titles on hub, trust, and static pages."""
import html
import pathlib
import re
import tempfile
import unittest

import badge_page
import hubs
import shell
import trust_pages

ROOT = pathlib.Path(__file__).resolve().parents[1]
OG_IMAGE = hubs.SITE + "/og-20261030.png"


def _meta(text, name):
    match = re.search(rf'<meta name="{re.escape(name)}" content="(.*?)">', text)
    return html.unescape(match.group(1)) if match else None


def _og(text, prop):
    match = re.search(rf'<meta property="{re.escape(prop)}" content="(.*?)">', text)
    return html.unescape(match.group(1)) if match else None


def _title(text):
    return html.unescape(re.search(r"<title>(.*?)</title>", text).group(1))


def _description(text):
    return html.unescape(re.search(r'<meta name="description" content="(.*?)">', text).group(1))


class HubSocialCards(unittest.TestCase):
    def test_hubs_page_emits_twitter_card_title_description_and_image(self):
        title = "About" + shell.SUFFIX
        desc = "Who publishes the index and how it is built from the official MCP registry."
        page = hubs.page(
            title,
            desc,
            hubs.SITE + "/about/",
            [("Home", hubs.SITE + "/"), ("About", hubs.SITE + "/about/")],
            "<h1>About</h1><p>x</p>",
        )
        self.assertEqual(_meta(page, "twitter:card"), "summary_large_image")
        self.assertEqual(_meta(page, "twitter:title"), title)
        self.assertEqual(_meta(page, "twitter:description"), desc)
        self.assertEqual(_meta(page, "twitter:image"), OG_IMAGE)
        self.assertEqual(_og(page, "og:title"), title)
        self.assertEqual(_og(page, "og:description"), desc)
        self.assertEqual(_og(page, "og:image"), OG_IMAGE)


class TrustPageSocialCardsAndTitles(unittest.TestCase):
    def test_trust_pages_have_twitter_cards_and_brand_once_in_title(self):
        pages = trust_pages.build({"generated_date": "2026-12-02"}, 30, 120, 40)
        self.assertEqual([slug for slug, _url, _text in pages],
                         ["about", "contact", "editorial-policy", "terms", "advertising", "corrections"])
        for slug, _url, text in pages:
            title = _title(text)
            desc = _description(text)
            self.assertEqual(_meta(text, "twitter:title"), title, slug)
            self.assertEqual(_meta(text, "twitter:description"), desc, slug)
            self.assertEqual(_meta(text, "twitter:image"), OG_IMAGE, slug)
            self.assertLessEqual(title.lower().count("getmcpindex"), 1, title)


class OtherIndexableTemplates(unittest.TestCase):
    def test_home_template_has_twitter_title_description_and_image(self):
        text = (ROOT / "index.source.html").read_text()
        title = _title(text)
        desc = _description(text)
        self.assertEqual(_meta(text, "twitter:card"), "summary_large_image")
        self.assertEqual(_meta(text, "twitter:title"), title)
        self.assertEqual(_meta(text, "twitter:description"), desc)
        self.assertEqual(_meta(text, "twitter:image"), OG_IMAGE)

    def test_badge_page_title_contains_the_brand_once(self):
        data = {
            "generated_date": "2026-12-02",
            "servers": [{"slug": "io-github-microsoft-playwright-mcp", "title": "Playwright MCP",
                         "name": "io.github.microsoft/playwright-mcp", "npm_weekly": 100}],
        }
        with tempfile.TemporaryDirectory() as folder:
            badge_page.write(folder, data)
            text = (pathlib.Path(folder) / "badge" / "index.html").read_text()
        title = _title(text)
        self.assertLessEqual(title.lower().count("getmcpindex"), 1, title)
        self.assertLessEqual(len(title), 60, title)
        self.assertEqual(_meta(text, "twitter:title"), title)
        self.assertEqual(_meta(text, "twitter:image"), OG_IMAGE)


if __name__ == "__main__":
    unittest.main()
