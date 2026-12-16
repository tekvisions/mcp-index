"""AdSense on getmcpindex (Niko, Dec 16, 2026): slots on every page type behind the three ads flags,
off until AdSense approves. Same release gates as percentease, calcmycompound and keyspoken."""
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

FLAGS = ("NEXT_PUBLIC_ADS_ENABLED", "NEXT_PUBLIC_ADS_APPROVED", "NEXT_PUBLIC_ADS_CONSENT_READY")
META = '<meta name="google-adsense-account" content="ca-pub-6925791999163076">'
SLOT = re.compile(r'<aside class="ad ad--(\w+)"[^>]*data-ad-frame="(\w+)"')
_BUILDS = {}


def _with_flags(values, fn):
    saved = {k: os.environ.get(k) for k in FLAGS}
    try:
        for k in FLAGS:
            if values.get(k) is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = values[k]
        return fn()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def build(on):
    key = "on" if on else "off"
    if key not in _BUILDS:
        import preview_concept_d
        out = pathlib.Path(tempfile.mkdtemp(prefix="gmi-ads-" + key + "-")) / "site"
        _with_flags({k: "true" for k in FLAGS} if on else {}, lambda: preview_concept_d.build(out))
        _BUILDS[key] = out
    return _BUILDS[key]


def pages(root):
    return sorted(p for p in root.rglob("*.html") if p.name != "privacy.html")


def kinds(text):
    return [m.group(2) for m in SLOT.finditer(text)]


class FlagsOff(unittest.TestCase):
    def test_every_page_carries_the_publisher_meta_tag_and_no_ad_code(self):
        root = build(False)
        files = pages(root)
        self.assertGreater(len(files), 100)
        for f in files:
            t = f.read_text()
            self.assertIn(META, t, f)
            self.assertEqual(t.count(META), 1, f)
            self.assertNotIn("data-ad-frame", t, f)
            self.assertNotIn("advertising.js", t, f)
            self.assertNotIn("adsbygoogle", t, f)

    def test_any_flag_missing_or_not_true_keeps_ads_off(self):
        import ads
        on = {k: "true" for k in FLAGS}
        self.assertTrue(ads.enabled(on))
        for k in FLAGS:
            for bad in (None, "", "false", "TRUE", "1"):
                env = dict(on)
                if bad is None:
                    env.pop(k)
                else:
                    env[k] = bad
                self.assertFalse(ads.enabled(env), (k, bad))
                self.assertEqual(ads.slot("end", env=env), "")
                self.assertEqual(ads.script(env=env), "")

    def test_footer_keeps_the_privacy_choices_control(self):
        t = (build(False) / "index.html").read_text()
        self.assertIn('data-ad-privacy hidden>Advertising privacy choices</button>', t)


class FlagsOn(unittest.TestCase):
    def read(self, rel):
        return (build(True) / rel).read_text()

    def test_home_has_a_banner_after_the_hero_and_one_before_the_footer(self):
        t = self.read("index.html")
        self.assertEqual(kinds(t), ["hero", "end"])
        hero = t.index('data-ad-frame="hero"')
        self.assertLess(t.index('id="home-hero"'), hero)
        self.assertLess(t.index("</section>", t.index('id="home-hero"')), hero)
        self.assertLess(hero, t.index('id="index"'))
        self.assertLess(t.index('data-ad-frame="end"'), t.index('<footer class="ft"'))

    def test_server_pages_get_one_after_the_install_area_and_one_at_the_end(self):
        root = build(True)
        details = sorted((root / "s").glob("*/index.html"))
        self.assertGreater(len(details), 100)
        for f in details:
            t = f.read_text()
            self.assertEqual(kinds(t), ["mid", "end"], f)
            mid = t.index('data-ad-frame="mid"')
            self.assertLess(t.index('id="install"'), mid, f)
            # never straight after the install section or its action buttons: the facts grid sits between
            self.assertLess(t.index('id="facts"'), mid, f)

    def test_every_other_page_gets_exactly_one_slot_at_the_end(self):
        root = build(True)
        special = {root / "index.html"} | set((root / "s").glob("*/index.html"))
        others = [f for f in pages(root) if f not in special]
        self.assertGreater(len(others), 30)
        for f in others:
            t = f.read_text()
            ks = [k for k in kinds(t) if k != "feed"]
            self.assertEqual(ks, ["end"], f)
            self.assertLess(t.index('data-ad-frame="end"'), t.index('<footer class="ft"'), f)

    def test_slots_never_sit_next_to_install_or_copy_buttons(self):
        for f in pages(build(True)):
            t = f.read_text()
            for m in SLOT.finditer(t):
                end = t.index("</aside>", m.start()) + len("</aside>")
                near = t[max(0, m.start() - 300):m.start()] + t[end:end + 300]
                for bad in ("data-copy=", 'class="copy"', "cbtn", 'id="install"', "d-actions"):
                    self.assertNotIn(bad, near, (f, m.group(2), bad))

    def test_slot_markup_is_small_labelled_and_reserved(self):
        import ads
        on = {k: "true" for k in FLAGS}
        for kind in ("hero", "feed", "mid", "end"):
            s = ads.slot(kind, env=on)
            self.assertLess(len(s), 700, kind)
            self.assertIn('aria-label="Advertisement"', s)
            self.assertIn('<div class="ad__label">Advertisement</div>', s)
            self.assertIn('class="ad__house"', s)
            self.assertIn('data-ad-client="ca-pub-6925791999163076"', s)
            self.assertRegex(s, r'data-ad-slot="\d+"')
            self.assertNotIn('class="adsbygoogle', s)  # the class is added only when the unit is requested

    def test_long_newest_first_lists_get_an_in_feed_slot_after_every_12_rows(self):
        import ads
        on = {k: "true" for k in FLAGS}
        rows = [f'<a class="row" href="/s/{i}">{i}</a>' for i in range(30)]
        t = ads.feed(rows, env=on)
        self.assertEqual(kinds(t), ["feed", "feed"])
        self.assertLess(t.index('href="/s/11"'), t.index('data-ad-frame="feed"'))
        self.assertLess(t.index('data-ad-frame="feed"'), t.index('href="/s/12"'))
        self.assertEqual(kinds(ads.feed(rows[:12], env=on)), [])  # never after the last row
        self.assertEqual(kinds(ads.feed(rows[:13], env=on)), ["feed"])
        self.assertEqual(ads.feed(rows, env={}), "".join(rows))

    def test_category_lists_use_the_in_feed_helper_but_rankings_do_not(self):
        src = (ROOT / "hubs.py").read_text()
        self.assertIn('ads.feed(row(x) for x in listed[:LISTED_CAP])', src)
        self.assertIn('ads.feed(row(x) for x in ext[:EXTENDED_CAP])', src)
        self.assertIn('ads.feed(row(x) for x in rem[:LISTED_CAP])', src)
        self.assertNotIn("ads.feed(used_row", src)
        self.assertIn("ads.feed(cards)", (ROOT / "render_catalog.py").read_text())

    def test_the_sdk_loader_is_included_once_and_deferred(self):
        for f in pages(build(True)):
            t = f.read_text()
            tags = re.findall(r'<script[^>]*src="/advertising\.js"[^>]*>', t)
            self.assertEqual(len(tags), 1, f)
            self.assertIn(" defer", tags[0])
            self.assertIn('data-client="ca-pub-6925791999163076"', tags[0])
            self.assertIn('data-host="getmcpindex.com"', tags[0])
            self.assertNotIn("pagead2.googlesyndication.com", t, f)  # the SDK itself is added by advertising.js on first interaction


class StaticFiles(unittest.TestCase):
    def test_ads_txt(self):
        self.assertIn("google.com, pub-6925791999163076, DIRECT, f08c47fec0942fa0", (ROOT / "ads.txt").read_text().splitlines())

    def test_csp_allows_adsense_and_keeps_the_frame_lock(self):
        hdrs = json.loads((ROOT / "vercel.json").read_text())["headers"][0]["headers"]
        csp = next(h["value"] for h in hdrs if h["key"] == "Content-Security-Policy")
        d = {p.split()[0]: p.split()[1:] for p in (x.strip() for x in csp.split(";")) if p}
        for host in ("https://pagead2.googlesyndication.com", "https://fundingchoicesmessages.google.com", "https://*.adtrafficquality.google"):
            self.assertIn(host, d["script-src"])
        for host in ("https://googleads.g.doubleclick.net", "https://tpc.googlesyndication.com", "https://fundingchoicesmessages.google.com", "https://www.google.com"):
            self.assertIn(host, d["frame-src"])
        self.assertIn("https:", d["img-src"])
        self.assertIn("https://pagead2.googlesyndication.com", d["connect-src"])
        self.assertEqual(d["frame-ancestors"], ["'none'"])
        self.assertEqual(d["object-src"], ["'none'"])

    def test_workflows_pass_the_three_flags_to_the_build(self):
        for wf in ("update.yml", "reviewed-refresh.yml"):
            src = (ROOT / ".github" / "workflows" / wf).read_text()
            for k in FLAGS:
                self.assertIn(k + ": ${{ vars." + k + " }}", src, (wf, k))

    def test_style_reserves_the_box_like_percentease(self):
        css = (ROOT / "style.css").read_text()
        self.assertRegex(css, r"\.ad__body\{[^}]*min-block-size:var\(--ad-body-block\)")
        self.assertIn('.ad__body:has(>ins[data-ad-status="filled"])>.ad__house{visibility:hidden}', css)


class Copy(unittest.TestCase):
    OLD = ("no third-party requests", "No ads are served", "Advertising is on hold", "configured but held",
           "we don't track you", "no third-party tracking requests", "No ad appears inside a list")

    def test_no_stale_no_ads_promises(self):
        for on in (False, True):
            for f in pages(build(on)):
                t = f.read_text()
                for phrase in self.OLD:
                    self.assertNotIn(phrase, t, (on, f, phrase))

    def test_privacy_page_explains_adsense_cookies_and_consent(self):
        for on in (False, True):
            t = (build(on) / "privacy" / "index.html").read_text()
            for sid in ("adsense", "cookies", "consent"):
                self.assertIn(f'id="{sid}"', t, (on, sid))
            for phrase in ("Google AdSense", "Advertising privacy choices", "https://policies.google.com/technologies/ads", "contact@kymatalabs.com"):
                self.assertIn(phrase, t, (on, phrase))
        self.assertIn("Ads are not live yet", (build(False) / "privacy" / "index.html").read_text())
        self.assertIn("Ads are live", (build(True) / "privacy" / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()
