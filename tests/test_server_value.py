import json, re, unittest

import build_data, server_value as sv


def row(name, cat="Databases", **kw):
    base = {"name": name, "slug": name.replace("/", "-").replace(".", "-"), "title": name.split("/")[-1], "category": cat,
            "description": "Query PostgreSQL databases with read-only SQL from any client", "transport": "Local",
            "repository": f"https://github.com/o/{name.split('/')[-1]}", "updated_at": "2026-11-28T00:00:00Z", "updated_days": 4,
            "version": "1.0.0", "pkg_ids": {"npm": name.split("/")[-1]},
            "packages": [{"registryType": "npm", "identifier": name.split("/")[-1], "transport": {"type": "stdio"}}]}
    return dict(base, **kw)


class Trend(unittest.TestCase):
    def test_direction_uses_four_week_means(self):
        self.assertEqual(sv.trend_direction([100] * 8 + [130] * 4), "rising")
        self.assertEqual(sv.trend_direction([100] * 8 + [70] * 4), "falling")
        self.assertEqual(sv.trend_direction([100] * 12), "steady")
        self.assertEqual(sv.trend_direction([0] * 4 + [5] * 8), "new")
        self.assertIsNone(sv.trend_direction([0] * 12))
        self.assertIsNone(sv.trend_direction(None))

    def test_chart_is_dated_and_carries_a_data_table(self):
        s = row("io.github.o/pg", npm_weeks=list(range(1, 13)), npm_through="2026-12-01", npm_weekly=12)
        html = sv.trend_block(s, "Pg")
        self.assertIn("12 downloads in the week to 2026-12-01", html)
        self.assertEqual(html.count("<path"), 12)
        self.assertIn("<td>2026-09-15</td><td>1</td>", html)  # first week ends 11 weeks before the last
        self.assertIn('role="img"', html)
        self.assertEqual(sv.trend_block(row("x/none"), "None"), "")


class Alternatives(unittest.TestCase):
    def test_excludes_same_repo_and_package_and_explains_why(self):
        me = row("io.github.o/pg", npm_weekly=50)
        same_repo = row("io.github.o/pg-two", repository="https://github.com/o/pg.git")
        same_pkg = row("io.github.z/fork", pkg_ids={"npm": "pg"})
        other = row("io.github.q/sql", npm_weekly=900, npm_fetched="2026-12-01", transport="Remote")
        alts = sv.alternatives(me, [me, same_repo, same_pkg, other])
        self.assertEqual([x["name"] for x in alts], ["io.github.q/sql"])
        self.assertIn("Also in Databases; 900 npm downloads in the week to Dec 1, 2026; remote instead of local", sv._reason(me, other))


class Maintenance(unittest.TestCase):
    def test_unfetched_fields_are_omitted_not_reported_missing(self):
        labels = [k for k, _, _ in sv.maintenance(row("x/a", github={"stars": 3}), "2026-12-02")]
        self.assertNotIn("License", labels)
        got = {k: (v, st) for k, v, st in sv.maintenance(row("x/a", github={"stars": 3, "license": None, "pushed_at": "2026-01-02", "fetched": "2026-12-02"}), "2026-12-02")}
        self.assertEqual(got["License"], ("None detected by GitHub", "warn"))
        self.assertEqual(got["Last commit pushed"][1], "warn")  # over 180 days
        self.assertEqual(sv.maintenance(row("x/a", github={"stars": 3, "archived": True}), "2026-12-02")[1][2], "warn")

    def test_singular_star(self):
        self.assertIn("1 GitHub star;", sv._reason(row("x/a"), row("x/b", github={"stars": 1})))


class Faq(unittest.TestCase):
    def test_answers_come_from_page_facts(self):
        s = row("io.github.o/pg", npm_weekly=40, npm_fetched="2026-12-01", github={"stars": 12, "pushed_at": "2026-11-20", "fetched": "2026-12-01"})
        qa = dict(sv.faq(s, "Pg", "Pg is a local MCP server.", build_data.client_setup(s), [row("io.github.q/sql")]))
        self.assertIn("claude mcp add --transport stdio pg -- npx -y pg", qa["How do I add Pg to Claude Code?"])
        self.assertEqual(qa["Is Pg still maintained?"], "Its registry entry was last updated on 2026-11-28. Its GitHub repository was last pushed on 2026-11-20.")
        self.assertIn("40 npm downloads in the week to 2026-12-01 and 12 GitHub stars on 2026-12-01", qa["How popular is Pg?"])
        self.assertIn("sql", qa["What are alternatives to Pg?"])


class DetailPages(unittest.TestCase):
    def test_only_indexable_pages_get_the_module_and_faq_markup(self):
        rich = row("io.github.o/pg", npm_weekly=500, npm_fetched="2026-12-01", npm_weeks=[40] * 12, npm_through="2026-12-01",
                   github={"stars": 30, "pushed_at": "2026-11-20", "fetched": "2026-12-01", "license": "MIT"})
        alt = row("io.github.q/sql", npm_weekly=300, npm_fetched="2026-12-01")
        thin = row("io.github.t/thin", description="Short")
        rows = [rich, alt, thin]
        build_data.mark_index_tier(rows)
        pages = {}
        build_data.generate_details({"servers": rows, "generated_date": "2026-12-02"}, page_sink=lambda slug, b: pages.__setitem__(slug, b.decode()))
        page = pages[rich["slug"]]
        for anchor in ('id="trend"', 'id="maintenance"', 'id="alternatives"', 'id="faq"', '"FAQPage"', 'href="/editorial-policy/#signals"'):
            self.assertIn(anchor, page)
        self.assertIn("MIT", page)
        levels = [int(n) for n in re.findall(r"<h([1-6])\b", page)]
        self.assertTrue(all(b - a <= 1 for a, b in zip(levels, levels[1:])), levels)
        thin_page = pages[thin["slug"]]
        for anchor in ('id="trend"', 'id="faq"', '"FAQPage"'):
            self.assertNotIn(anchor, thin_page)
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1))
        self.assertEqual([x["@type"] for x in ld], ["BreadcrumbList", "SoftwareApplication", "FAQPage"])


if __name__ == "__main__":
    unittest.main()
