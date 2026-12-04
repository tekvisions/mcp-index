"""Launch gate fixes: list pages describe themselves, a branded 404, distinct meta descriptions."""
import json, pathlib, re, subprocess, tempfile, unittest

import build_data, hubs
from tests.test_redesign import TOP, home_pages

ROOT = pathlib.Path(__file__).resolve().parents[1]


class CatalogPages(unittest.TestCase):
    def test_page_two_has_its_own_h1_share_tags_and_no_faq_markup(self):
        home, page2 = home_pages(TOP)
        self.assertEqual(len(re.findall(r"<h1\b", page2)), 1)
        self.assertIn("MCP server list, page 2 of 2</h1>", page2)
        self.assertIn('<meta property="og:url" content="https://getmcpindex.com/catalog/2/">', page2)
        self.assertNotIn('"FAQPage"', page2)
        self.assertIn('"BreadcrumbList"', page2)
        levels = [int(n) for n in re.findall(r"<h([1-6])\b", page2)]
        self.assertTrue(all(b - a <= 1 for a, b in zip(levels, levels[1:])), levels)
        self.assertIn('"FAQPage"', home)
        self.assertIn('<meta property="og:url" content="https://getmcpindex.com/">', home)


class NotFound(unittest.TestCase):
    def test_404_page_is_branded_and_not_indexable(self):
        page = hubs.not_found()
        self.assertIn("<h1>That page isn't in the index</h1>", page)
        self.assertIn("Page not found", page)
        self.assertIn('<meta name="robots" content="noindex">', page)
        self.assertNotIn('rel="canonical"', page)
        self.assertNotIn('property="og:url"', page)

    def test_function_serves_the_branded_404_for_unknown_servers(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "index.js").write_text((ROOT / "packed_pages.js").read_text())
            (d / "pages.json").write_text("{}"); (d / "pages.bin").write_bytes(b""); (d / "dictionary.bin").write_bytes(b"x")
            (d / "404.html").write_text("<h1>Page not found</h1>")
            js = ("const f=require(process.argv[1]+'/index.js');const r={h:{},setHeader(k,v){this.h[k]=v},end(b){console.log(JSON.stringify([this.statusCode,this.h['Content-Type'],String(b)]))}};"
                  "f({method:'GET',url:'/s/nope'},r)")
            out = json.loads(subprocess.run(["node", "-e", js, str(d)], capture_output=True, text=True, check=True).stdout)
            self.assertEqual(out, [404, "text/html; charset=utf-8", "<h1>Page not found</h1>"])


class Ranking(unittest.TestCase):
    def test_one_package_never_fills_two_rows(self):
        import release_pipeline
        rows = [{"slug": "a", "name": "io.github.e2e-inc/e2e", "title": "E2e", "npm_weekly": 900, "pkg_ids": {"npm": "e2e"}},
                {"slug": "b", "name": "io.github.tester-army/e2e", "title": "E2e", "npm_weekly": 900, "pkg_ids": {"npm": "e2e"}},
                {"slug": "c", "name": "io.github.x/c", "title": "C", "npm_weekly": 500, "pkg_ids": {"npm": "c"}}]
        self.assertEqual([x["slug"] for x in release_pipeline.top_installed(rows)], ["a", "c"])

    def test_bars_are_linear_to_the_leader(self):
        top = [dict(TOP[0], npm_weekly=3_000_000), dict(TOP[1], npm_weekly=1_000_000)]
        home, _ = home_pages(top)
        widths = re.findall(r'<div class="bar" aria-hidden="true"><i style="width:(\d+)%"></i></div>', home)
        self.assertEqual(widths, ["100", "33"])
        self.assertIn("/wk", home)


class IndexTiers(unittest.TestCase):
    def test_only_the_high_value_tier_is_indexable(self):
        desc = "Query PostgreSQL databases with read-only SQL"
        def row(name, repo="https://github.com/a/b", **kw):
            return dict({"name": name, "repository": repo, "description": desc}, **kw)
        rows = [row("npm-only", repo=None, npm_weekly=100),
                row("npm-low", repo=None, npm_weekly=99),
                row("mono-a", repo="https://github.com/a/mono", github={"stars": 500}, npm_weekly=40),
                row("mono-b", repo="https://github.com/a/mono.git/", github={"stars": 500}),
                row("few-stars", repo="https://github.com/a/few", github={"stars": 9}),
                row("archived", repo="https://github.com/a/old", github={"stars": 900, "archived": True}),
                row("short", repo="https://github.com/a/short", github={"stars": 900}, description="Short"),
                row("bare", repo=None),
                row("terse-popular", repo="https://github.com/a/pw", github={"stars": 40000}, npm_weekly=9_000_000, description="Playwright Tools for MCP"),
                row("terse-quiet", repo="https://github.com/a/tq", github={"stars": 20}, description="Tools for MCP")]
        self.assertEqual(build_data.mark_index_tier(rows), 4)
        # "short" has 900 credited stars, which waives the description floor; "terse-quiet" (20 stars) does not
        self.assertEqual([x["name"] for x in rows if build_data.indexable(x)], ["npm-only", "mono-a", "short", "terse-popular"])
        self.assertFalse(build_data.indexable({"name": "unmarked", "npm_weekly": 10_000}))


class Descriptions(unittest.TestCase):
    def test_reused_publisher_descriptions_get_distinct_snippets(self):
        same = "Real local JSON analysis of visitor rules window in the Newborns lane with twenty five tools for agents"
        rows = [{"name": f"io.github.x/s{i}", "description": same, "transport": "Remote"} for i in range(3)]
        rows += [{"name": "ai.livecore/" + w + "-crop-resize-vertical-broll-b-roll-motion-graphics-animation-title-chromakey", "description": same, "transport": "Remote"} for w in ("reframe", "editor")]
        rows.append({"name": "io.github.y/solo", "description": "Something else entirely for a solo server", "transport": "Local"})
        out = build_data.unique_descriptions(rows)
        self.assertEqual(len(set(out.values())), 6)
        for v in out.values():
            self.assertLessEqual(len(v), 160)
            self.assertGreaterEqual(len(v), 70)
        self.assertIn("io.github.x/s1", out["io.github.x/s1"])
        self.assertEqual(out["io.github.y/solo"], build_data.seo_description(rows[-1]))


class TrustPages(unittest.TestCase):
    def test_trust_pages_meet_the_page_contract_and_are_linked(self):
        import shell, trust_pages
        pages = trust_pages.build({"generated_date": "2026-12-02"}, 30, 120, 40)
        self.assertEqual([s for s, _, _ in pages], ["about", "contact", "editorial-policy", "terms", "advertising", "corrections"])
        titles, descs = set(), set()
        for slug, url, text in pages:
            self.assertEqual(url, f"https://getmcpindex.com/{slug}/")
            title = re.search(r"<title>(.*?)</title>", text).group(1)
            desc = re.search(r'<meta name="description" content="(.*?)">', text).group(1)
            self.assertLessEqual(len(title), 60, title); self.assertIn("getmcpindex", title)
            self.assertTrue(120 <= len(desc.replace("&amp;", "&")) <= 160, (slug, len(desc)))
            titles.add(title); descs.add(desc)
            self.assertEqual(len(re.findall(r"<h1\b", text)), 1)
            self.assertIn("By the Kymata Labs editorial team", text)
            self.assertIn(f'<link rel="canonical" href="{url}">', text)
            self.assertNotIn("noindex", text)
            self.assertIn(f'href="/{slug}/"', shell.footer())
        self.assertEqual((len(titles), len(descs)), (6, 6))


class CategoryFallback(unittest.TestCase):
    def cat(self, desc, name="io.github.x/y"):
        return build_data.categorize(build_data.category_text("", desc, name))

    def test_fallback_only_catches_what_the_first_pass_leaves_in_other(self):
        self.assertEqual(self.cat("Query PostgreSQL databases with read-only SQL"), "Databases")
        # "build" is a fallback word, but a first-pass match always wins
        self.assertEqual(self.cat("Build and deploy apps to Vercel"), "Cloud & Infrastructure")
        self.assertEqual(self.cat("Matches every delivered shipment to its proof of delivery"), "Business Operations")
        self.assertEqual(self.cat("Create and study spaced-repetition flashcards"), "Education & Reference")
        self.assertEqual(self.cat("Fantasy Premier League projected points and captains"), "Sports & Games")
        self.assertEqual(self.cat("OpenTable reservation management: find slots, book, cancel"), "Maps & Travel")
        self.assertEqual(self.cat("Photoshop for AI agents"), "Design")
        self.assertEqual(self.cat("Persistent memory for AI assistants"), "AI & Models")
        self.assertEqual(self.cat("A rest stop: whisper, listen, reply"), "Other")

    def test_fallback_never_reorders_first_pass_categories(self):
        first = [n for n, _ in build_data.CATEGORY_RULES]
        self.assertEqual([n for n, _ in build_data._CATEGORY_RX[:len(first)]], first)
        self.assertEqual(len(build_data._CATEGORY_RX), len(first))


if __name__ == "__main__":
    unittest.main()
