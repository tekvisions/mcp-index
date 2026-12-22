"""Weekly "State of the MCP registry" report: every number comes from the snapshot rows and route history."""
import csv, datetime, html, io, json, pathlib, re, tempfile, unittest

import state_report


def row(name, slug, category="Developer Tools", transport="Local", registries=("npm",), npm_weekly=None, npm_weeks=None, npm_pkg=None):
    x = {"name": name, "slug": slug, "title": slug.title(), "category": category, "transport": transport,
         "registries": list(registries), "pkg_ids": {"npm": npm_pkg or slug} if "npm" in registries else {}}
    if npm_weekly is not None:
        x["npm_weekly"] = npm_weekly
    if npm_weeks is not None:
        x["npm_weeks"] = npm_weeks
        x["npm_through"] = "2026-12-13"
    return x


def weeks(prior, last):
    return [0] * 10 + [prior, last]


def fixture():
    servers = [
        row("io.github.a/alpha", "alpha", npm_weekly=50_000, npm_weeks=weeks(25_000, 50_000)),
        row("io.github.b/beta", "beta", npm_weekly=9_000, npm_weeks=weeks(1_000, 9_000)),
        # Same npm package as beta: one package, one row.
        row("io.github.b/beta-copy", "beta-copy", npm_weekly=9_000, npm_weeks=weeks(1_000, 9_000), npm_pkg="beta"),
        row("io.github.c/gamma", "gamma", category="Databases", npm_weekly=300, npm_weeks=weeks(10, 300)),
        row("com.d/remote", "remote", category="Databases", transport="Remote", registries=("hosted",)),
        row("com.e/docker", "docker", category="Databases", registries=("oci",)),
        row("com.f/py", "py", category="Search", registries=("pypi",)),
        row("com.g/none", "none", category="Search", transport=None, registries=()),
    ]
    data = {"generated_at": "2026-12-16T09:00:00+00:00", "generated_date": "2026-12-16", "registry_records": 100,
            "server_count": len(servers), "deleted_count": 5, "deprecated_count": 3, "outside_window_count": 84,
            "new_this_week": 4, "category_counts": {"Developer Tools": 3, "Databases": 3, "Search": 2}, "servers": servers, "extended": []}
    routes = {
        "old-bulk": {"name": "x/old", "first_complete_capture": "2026-11-06T10:00:00+00:00"},
        "w49a": {"name": "x/a", "first_complete_capture": "2026-12-01T10:00:00+00:00"},
        "w50a": {"name": "x/b", "first_complete_capture": "2026-12-08T10:00:00+00:00"},
        "w50b": {"name": "x/c", "first_complete_capture": "2026-12-13T23:00:00+00:00"},
        "w51a": {"name": "x/d", "first_complete_capture": "2026-12-14T01:00:00+00:00"},
        "w51b": {"name": "x/e", "first_complete_capture": "2026-12-15T01:00:00+00:00"},
        "w51c": {"name": "x/f", "first_complete_capture": "2026-12-16T09:00:00+00:00"},
        "undated": {"name": "x/g"},
    }
    return data, routes


class WeekKeys(unittest.TestCase):
    def test_iso_week_key_and_bounds(self):
        self.assertEqual(state_report.week_key("2026-12-16"), "2026-w51")
        self.assertEqual(state_report.week_bounds("2026-w51"), ("2026-12-14", "2026-12-20"))
        self.assertEqual(state_report.week_key("2027-01-01"), "2026-w53")


class Compute(unittest.TestCase):
    def setUp(self):
        data, routes = fixture()
        self.r = state_report.compute(data, routes)

    def test_headline_counts_come_from_the_snapshot(self):
        r = self.r
        self.assertEqual(r["week"], "2026-w51")
        self.assertEqual((r["week_start"], r["week_end"]), ("2026-12-14", "2026-12-20"))
        self.assertEqual(r["snapshot"], "2026-12-16T09:00:00+00:00")
        self.assertEqual(r["registry_records"], 100)
        self.assertEqual(r["listed"], 8)
        self.assertEqual((r["deprecated"], r["deleted"], r["outside_window"]), (3, 5, 84))
        self.assertEqual(r["versions_published_last_7_days"], 4)

    def test_new_identities_are_counted_from_route_history_by_iso_week(self):
        self.assertEqual(self.r["new_identities"], {"this_week": 3, "prior_week": 2})
        trend = self.r["weekly_new_identities"]
        self.assertEqual([t["week"] for t in trend], ["2026-w49", "2026-w50", "2026-w51"])
        self.assertEqual([t["count"] for t in trend], [1, 2, 3])
        self.assertTrue(trend[-1]["partial"])
        self.assertFalse(trend[0]["partial"])

    def test_transport_package_and_category_breakdowns(self):
        self.assertEqual(self.r["transports"], {"Local (stdio)": 6, "Remote (hosted)": 1, "Not declared": 1})
        self.assertEqual(dict(self.r["package_types"]), {"npm": 4, "Docker (OCI)": 1, "PyPI": 1, "Remote endpoint only": 1, "None declared": 1})
        self.assertEqual(self.r["top_categories"][0], ["Databases", 3])
        self.assertEqual(self.r["top_categories"][1], ["Developer Tools", 3])

    def test_most_downloaded_counts_each_npm_package_once(self):
        top = self.r["most_downloaded"]
        self.assertEqual([x["slug"] for x in top], ["alpha", "beta", "gamma"])
        self.assertEqual(top[0]["weekly_downloads"], 50_000)
        self.assertEqual(top[0]["npm_package"], "alpha")

    def test_fastest_growing_needs_a_real_base_and_uses_real_weeks(self):
        grow = self.r["fastest_growing"]
        self.assertEqual([x["slug"] for x in grow], ["beta", "alpha"])
        self.assertEqual(grow[0]["prior_week"], 1_000)
        self.assertEqual(grow[0]["last_week"], 9_000)
        self.assertEqual(grow[0]["growth_pct"], 800.0)
        self.assertEqual(self.r["npm_week_ending"], "2026-12-13")
        self.assertEqual(self.r["fastest_growing_min_prior_week"], state_report.MIN_GROWTH_BASE)


class Merge(unittest.TestCase):
    def test_merge_keeps_past_weeks_and_replaces_the_current_one(self):
        data, routes = fixture()
        now = state_report.compute(data, routes)
        old = dict(now, week="2026-w50", week_start="2026-12-07", week_end="2026-12-13", listed=7)
        stale_same_week = dict(now, listed=1)
        merged = state_report.merge({"2026-w50": old, "2026-w51": stale_same_week, "junk": {"week": "nope"}, "2026-w49": "bad"}, now)
        self.assertEqual(list(merged), ["2026-w50", "2026-w51"])
        self.assertEqual(merged["2026-w51"]["listed"], 8)
        self.assertEqual(merged["2026-w50"]["listed"], 7)
        self.assertEqual(state_report.merge(None, now), {"2026-w51": now})


class Write(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.static = pathlib.Path(self.tmp.name)
        data, routes = fixture()
        self.data = data
        now = state_report.compute(data, routes)
        old = dict(now, week="2026-w50", week_start="2026-12-07", week_end="2026-12-13", snapshot="2026-12-13T09:00:00+00:00", snapshot_date="2026-12-13", listed=7)
        self.reports = state_report.merge({"2026-w50": old}, now)
        self.urls = state_report.write(self.static, data, self.reports)

    def page(self, rel):
        return (self.static / rel).read_text()

    def test_writes_latest_and_one_permalink_per_week_plus_downloads(self):
        self.assertTrue((self.static / "state-of-mcp/index.html").is_file())
        self.assertTrue((self.static / "state-of-mcp/2026-w51/index.html").is_file())
        self.assertTrue((self.static / "state-of-mcp/2026-w50/index.html").is_file())
        self.assertEqual(sorted(u for u, _ in self.urls), sorted([
            "https://getmcpindex.com/state-of-mcp/", "https://getmcpindex.com/state-of-mcp/2026-w51/", "https://getmcpindex.com/state-of-mcp/2026-w50/"]))
        files = sorted(str(p.relative_to(self.static)) for p in self.static.rglob("*") if p.is_file())
        # One HTML file per week; the downloads hold every week (the release has a file budget).
        self.assertEqual(files, ["state-of-mcp/2026-w50/index.html", "state-of-mcp/2026-w51/index.html", "state-of-mcp/index.html",
                                 "state-of-mcp/state-of-mcp.csv", "state-of-mcp/state-of-mcp.json"])

    def test_json_download_is_the_persisted_reports(self):
        body = json.loads(self.page("state-of-mcp/state-of-mcp.json"))
        self.assertEqual(body["latest"], "2026-w51")
        self.assertEqual(body["weeks"]["2026-w51"]["listed"], 8)
        self.assertEqual(body["weeks"]["2026-w50"]["listed"], 7)

    def test_csv_download_is_long_format_with_every_week(self):
        rows = list(csv.DictReader(io.StringIO(self.page("state-of-mcp/state-of-mcp.csv"))))
        self.assertEqual(list(rows[0]), ["week", "snapshot", "metric", "key", "value"])
        listed = {r["week"]: r["value"] for r in rows if r["metric"] == "listed"}
        self.assertEqual(listed, {"2026-w50": "7", "2026-w51": "8"})
        self.assertIn({"week": "2026-w51", "snapshot": "2026-12-16T09:00:00+00:00", "metric": "most_downloaded", "key": "alpha", "value": "50000"}, rows)

    def test_page_has_dataset_schema_citation_and_real_numbers(self):
        html = self.page("state-of-mcp/2026-w51/index.html")
        self.assertIn('<link rel="canonical" href="https://getmcpindex.com/state-of-mcp/2026-w51/">', html)
        graph = [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html)]
        nodes = [n for g in graph for n in (g if isinstance(g, list) else [g])]
        ds = next(n for n in nodes if n.get("@type") == "Dataset")
        self.assertEqual(ds["url"], "https://getmcpindex.com/state-of-mcp/2026-w51/")
        self.assertEqual(ds["temporalCoverage"], "2026-12-14/2026-12-20")
        self.assertEqual({d["encodingFormat"] for d in ds["distribution"]}, {"application/json", "text/csv"})
        self.assertIn("isBasedOn", ds)
        self.assertIn('id="cite"', html)
        self.assertIn("State of the MCP registry, week 51 of 2026", html)
        self.assertIn("https://getmcpindex.com/state-of-mcp/2026-w51/", html)
        self.assertIn('class="copy"', html)
        self.assertIn('href="/state-of-mcp/state-of-mcp.csv"', html)
        self.assertIn('href="/state-of-mcp/state-of-mcp.json"', html)
        self.assertIn('href="/s/alpha"', html)
        self.assertIn("50,000", html)
        self.assertIn("800%", html)
        # Charts are plain HTML and CSS: no chart script.
        self.assertIn('class="sr-cols"', html)
        self.assertIn('class="sr-bars"', html)
        self.assertNotIn("chart.js", html.lower())

    def test_latest_page_links_every_permalink_and_old_weeks_stay_frozen(self):
        latest = self.page("state-of-mcp/index.html")
        self.assertIn('<link rel="canonical" href="https://getmcpindex.com/state-of-mcp/">', latest)
        self.assertIn('href="/state-of-mcp/2026-w50/"', latest)
        self.assertIn('href="/state-of-mcp/2026-w51/"', latest)
        old = self.page("state-of-mcp/2026-w50/index.html")
        self.assertIn("2026-12-07", old)
        self.assertNotIn("2026-12-16T09:00", old.split('id="archive"')[0])

    def test_page_never_prints_a_number_the_report_does_not_hold(self):
        html = self.page("state-of-mcp/2026-w51/index.html")
        main = html.split("<main", 1)[1].split("</main>", 1)[0]
        main = re.sub(r"<script.*?</script>|<time.*?</time>", "", main, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", main)
        allowed = set()
        def walk(v):
            if isinstance(v, bool):
                return
            if isinstance(v, (int, float)):
                allowed.update({f"{v:,}", str(v), f"{v:g}", f"{v:,.0f}"})
            elif isinstance(v, str):
                allowed.update(re.findall(r"\d[\d,.]*", v))
            elif isinstance(v, dict):
                [walk(x) for x in v.values()]
            elif isinstance(v, list):
                [walk(x) for x in v]
        for r in self.reports.values():
            walk(r)
        allowed |= {"30", "7", "12", "10", "2026", "51", "50", "1", "0", "100"}
        r = self.reports["2026-w51"]
        allowed |= {f"{100 * r['transports'][k] / r['listed']:.1f}" for k in r["transports"]}
        allowed |= {f"{100 * n / r['listed']:.1f}" for _, n in r["top_categories"]}
        allowed |= {f"{100 * n / r['listed']:.1f}" for _, n in r["package_types"]}
        stray = [n.rstrip(".,") for n in re.findall(r"\d[\d,.]*", text) if n.rstrip(".,") not in allowed]
        self.assertEqual(stray, [], "every figure on the page must come from the persisted report")


def _decoded_title(page):
    return html.unescape(re.search(r"<title>(.*?)</title>", page).group(1))


def _decoded_description(page):
    return html.unescape(re.search(r'<meta name="description" content="(.*?)">', page).group(1))


def _report_for_week(base, key):
    start, end = state_report.week_bounds(key)
    report = dict(base, week=key, week_start=start, week_end=end, snapshot_date=start, snapshot=start + "T09:00:00+00:00")
    return report


class TitleLength(unittest.TestCase):
    """Decoded <title> tags on /state-of-mcp/ pages must stay within 60 characters."""

    def setUp(self):
        data, routes = fixture()
        self.data = data
        self.base = state_report.compute(data, routes)

    def _write(self, reports):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        static = pathlib.Path(tmp.name)
        state_report.write(static, self.data, reports)
        return static

    def _assert_page_contract(self, page, label):
        title = _decoded_title(page)
        desc = _decoded_description(page)
        self.assertLessEqual(len(title), 60, f"{label}: {title!r} is {len(title)} chars")
        self.assertEqual(title.lower().count("getmcpindex"), 1, title)
        self.assertIn("<h1>State of the MCP registry</h1>", page)
        self.assertTrue(120 <= len(desc) <= 160, f"{label}: description is {len(desc)} chars: {desc}")

    def test_latest_and_weekly_pages_keep_titles_within_60_chars(self):
        reports = {
            "2026-w50": _report_for_week(self.base, "2026-w50"),
            "2026-w51": _report_for_week(self.base, "2026-w51"),
        }
        static = self._write(reports)
        self._assert_page_contract((static / "state-of-mcp/index.html").read_text(), "/state-of-mcp/")
        self._assert_page_contract((static / "state-of-mcp/2026-w51/index.html").read_text(), "/state-of-mcp/2026-w51/")
        self._assert_page_contract((static / "state-of-mcp/2026-w50/index.html").read_text(), "/state-of-mcp/2026-w50/")

    def test_worst_case_cross_month_and_cross_year_titles_stay_within_60_chars(self):
        # Longest _range() forms: "Sep 28–Oct 4, 2026" and "Dec 28–Jan 3, 2027".
        for key in ("2026-w40", "2026-w53"):
            reports = {key: _report_for_week(self.base, key)}
            static = self._write(reports)
            latest = (static / "state-of-mcp/index.html").read_text()
            weekly = (static / f"state-of-mcp/{key}/index.html").read_text()
            self._assert_page_contract(latest, f"/state-of-mcp/ ({key})")
            self._assert_page_contract(weekly, f"/state-of-mcp/{key}/")
            rng = state_report._range(reports[key])
            self.assertIn(rng, latest)
            self.assertIn(rng, weekly)

    def test_every_iso_week_title_stays_within_60_chars(self):
        for year in range(2024, 2033):
            for week in range(1, 54):
                try:
                    datetime.date.fromisocalendar(year, week, 1)
                except ValueError:
                    continue
                key = f"{year}-w{week:02d}"
                reports = {key: _report_for_week(self.base, key)}
                static = self._write(reports)
                self._assert_page_contract((static / "state-of-mcp/index.html").read_text(), f"/state-of-mcp/ ({key})")
                self._assert_page_contract((static / f"state-of-mcp/{key}/index.html").read_text(), f"/state-of-mcp/{key}/")


if __name__ == "__main__":
    unittest.main()
