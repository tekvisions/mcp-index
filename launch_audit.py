"""Launch gate: SEO / AEO / GEO audit of a running getmcpindex build.

python launch_audit.py https://getmcpindex.com            # live
python launch_audit.py http://127.0.0.1:8811 --local      # local build (sitemap host mapped to base)

Exit 0 only when every check passes. Prints one line per failure and a summary.
Stdlib only, so it runs anywhere the release runs.
"""
import argparse, collections, concurrent.futures, time, html.parser, json, random, re, sys, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET

HOST = "https://getmcpindex.com"
UA = "getmcpindex-launch-audit/1"
AI_BOTS = ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "PerplexityBot", "Google-Extended", "Applebot-Extended", "CCBot", "Bingbot", "Googlebot")
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPEN = urllib.request.build_opener(NoRedirect)


CACHE = {}


def prefetch(urls, workers=16):
    """Fetch many URLs in parallel into CACHE; get() then answers from it."""
    def one(u):
        try:
            CACHE[u] = get(u)
        except (urllib.error.URLError, OSError) as e:
            CACHE[u] = e
    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, [u for u in urls if u not in CACHE]))


def cached(url):
    r = CACHE.get(url) or get(url)
    if isinstance(r, Exception):
        raise r
    return r


def get(url, tries=4):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for n in range(tries):
        try:
            with OPEN.open(req, timeout=30) as r:
                return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError):  # network hiccup, not a site answer
            if n == tries - 1:
                raise
            time.sleep(2 ** n)


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.title, self.meta, self.links, self.h1, self.hrefs, self.ld, self.lang = "", {}, {}, 0, [], [], None
        self._in, self._buf = None, []

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._in, self._buf = "title", []
        elif tag == "meta":
            k = a.get("name") or a.get("property")
            if k:
                self.meta[k.lower()] = a.get("content") or ""
        elif tag == "link" and a.get("rel"):
            self.links.setdefault(a["rel"].lower(), a.get("href"))
        elif tag == "h1":
            self.h1 += 1
        elif tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in, self._buf = "ld", []

    def handle_data(self, d):
        if self._in:
            self._buf.append(d)

    def handle_endtag(self, tag):
        if self._in == "title" and tag == "title":
            self.title, self._in = "".join(self._buf).strip(), None
        elif self._in == "ld" and tag == "script":
            self.ld.append("".join(self._buf)); self._in = None


def ld_types(blobs, fails, where):
    out = set()
    def walk(x):
        if isinstance(x, dict):
            t = x.get("@type")
            for v in (t if isinstance(t, list) else [t]):
                if v:
                    out.add(v)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for b in blobs:
        try:
            walk(json.loads(b))
        except ValueError as e:
            fails.append(f"{where}: JSON-LD does not parse ({e})")
    return out


def kind(path):
    if path == "/": return "home"
    if path.startswith("/s/"): return "server"
    if path.startswith("/catalog/"): return "catalog"
    if path.startswith("/category/"): return "category"
    if path.startswith("/guides/") and path != "/guides/": return "guide"
    return "hub"


NEEDS = {"home": {"WebSite", "Organization", "FAQPage"}, "server": {"SoftwareApplication", "BreadcrumbList"},
         "category": {"BreadcrumbList", "ItemList"}, "guide": {"BreadcrumbList"}, "hub": {"BreadcrumbList"}, "catalog": {"BreadcrumbList", "ItemList"}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--local", action="store_true", help="base is not the canonical host")
    ap.add_argument("--sample", type=int, default=300, help="server pages to fetch (0 = all)")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    fails, warns = [], []
    F = fails.append

    # ---- site level ----
    s, h, robots = get(base + "/robots.txt")
    if s != 200: F(f"robots.txt -> {s}")
    if f"Sitemap: {HOST}/sitemap.xml" not in robots: F("robots.txt: no Sitemap line on canonical host")
    rules, agents, last = {}, [], None
    for line in robots.splitlines():
        k, _, v = line.split("#")[0].partition(":"); k, v = k.strip().lower(), v.strip()
        if k == "user-agent":
            agents = agents if last == "ua" else []
            agents.append(v); rules.setdefault(v, []); last = "ua"
        elif k in ("allow", "disallow"):
            last = k
            for g in agents:
                if k == "disallow": rules[g].append(v)
    for bot in AI_BOTS:
        if "/" in rules.get(bot, rules.get("*", [])):
            F(f"robots.txt blocks {bot}")
    s, h, idx = get(base + "/sitemap.xml")
    if s != 200: F(f"sitemap.xml -> {s}")
    urls, lastmods = [], 0
    try:
        root = ET.fromstring(idx)
        subs = [e.text for e in root.findall("s:sitemap/s:loc", NS)] or [None]
        for sub in subs:
            body = idx if sub is None else get(sub.replace(HOST, base) if a.local else sub)[2]
            for u in ET.fromstring(body).findall("s:url", NS):
                urls.append(u.find("s:loc", NS).text)
                lastmods += u.find("s:lastmod", NS) is not None
    except ET.ParseError as e:
        F(f"sitemap parse error: {e}")
    if not urls: F("sitemap: no URLs")
    off = [u for u in urls if not u.startswith(HOST + "/")]
    if off: F(f"sitemap: {len(off)} URLs off canonical host, e.g. {off[0]}")
    if len(set(urls)) != len(urls): F(f"sitemap: {len(urls) - len(set(urls))} duplicate URLs")
    if lastmods < len(urls): F(f"sitemap: {len(urls) - lastmods} URLs without lastmod")
    for path, must in (("/llms.txt", "getmcpindex"), ("/llms-full.txt", "getmcpindex")):
        s, h, t = get(base + path)
        if s != 200 or must not in t: F(f"{path} -> {s}, brand present={must in t}")
        if "mcp.kymatalabs.com" in t: F(f"{path} still names the old host")
    for miss in ("/definitely-not-a-page-404", "/s/definitely-not-a-server-404"):
        s, h, t = get(base + miss)
        if s != 404: F(f"{miss} returns {s}, want 404")
        elif "Page not found" not in t or 'name="robots" content="noindex"' not in t: F(f"{miss}: not the branded noindex 404 page")
    if not a.local:
        s, h, _ = get(HOST.replace("https://", "https://www.") + "/stats/")
        if s not in (301, 308) or h.get("Location", h.get("location", "")).rstrip("/") != HOST + "/stats":
            F(f"www -> {s} {h.get('Location')}, want 308 to apex with path")
        try:
            s, h, _ = get(HOST.replace("https", "http") + "/", tries=1)
            if s not in (301, 308): F(f"http -> {s}, want redirect to https")
        except (urllib.error.URLError, OSError) as e:  # some sandboxes only allow port 443
            warns.append(f"http -> https not checkable from here ({e})")

    # ---- pages ----
    servers = [u for u in urls if "/s/" in u]
    rest = [u for u in urls if "/s/" not in u]
    random.seed(7)
    pick = servers if a.sample == 0 else random.sample(servers, min(a.sample, len(servers)))
    titles, descs, seen_links = collections.Counter(), collections.Counter(), set()
    counts = collections.Counter()
    prefetch([base + (urllib.parse.urlsplit(u).path or "/") for u in rest + pick])
    for u in rest + pick:
        path = urllib.parse.urlsplit(u).path or "/"
        try:
            s, h, body = cached(base + path)
        except (urllib.error.URLError, OSError) as e:
            F(f"{path}: fetch failed ({e})"); continue
        k = kind(path); counts[k] += 1
        w = f"{path}"
        if s != 200: F(f"{w}: status {s}"); continue
        if "noindex" in h.get("X-Robots-Tag", h.get("x-robots-tag", "")).lower(): F(f"{w}: X-Robots-Tag noindex")
        p = Page(); p.feed(body)
        if p.lang != "en": F(f"{w}: html lang={p.lang}")
        if "viewport" not in p.meta: F(f"{w}: no viewport")
        if "noindex" in p.meta.get("robots", ""): F(f"{w}: meta robots noindex")
        if p.links.get("canonical") != u: F(f"{w}: canonical {p.links.get('canonical')} != {u}")
        t = html_unescape(p.title)
        if not t: F(f"{w}: no title")
        elif len(t) > 60: F(f"{w}: title {len(t)} chars: {t}")
        # long-tail server titles spend all 60 chars on the server; the brand reaches them via og:site_name
        if k != "server" and "getmcpindex" not in t.lower(): F(f"{w}: brand missing from title: {t}")
        if p.meta.get("og:site_name") != "getmcpindex": F(f"{w}: og:site_name={p.meta.get('og:site_name')}")
        if k == "catalog" and "FAQPage" in ld_types(p.ld, [], w): F(f"{w}: FAQPage markup duplicated off the home page")
        if k == "server":
            main_text = re.sub(r"<[^>]+>", " ", body[body.find("<main"):])[:2500]
            # AEO: an answer-first sentence naming the server and the registry; GEO: dated facts
            if not re.search(r"is an? [^.]{0,80}MCP server listed in the official MCP registry", main_text): F(f"{w}: no answer-first summary")
            if not re.search(r"20\d\d-\d\d-\d\d", main_text): F(f"{w}: no dated fact near the top")
        titles[t] += 1
        d = html_unescape(p.meta.get("description", ""))
        if not 70 <= len(d) <= 160: F(f"{w}: description {len(d)} chars")
        elif len(d) < 120: warns.append(f"{w}: description {len(d)} chars (<120)")
        descs[d] += 1
        if p.h1 != 1: F(f"{w}: {p.h1} h1 elements")
        for m in ("og:title", "og:description", "og:url", "og:image", "og:type", "og:site_name", "twitter:card"):
            if not p.meta.get(m): F(f"{w}: missing {m}")
        if p.meta.get("og:url") and p.meta["og:url"] != u: F(f"{w}: og:url {p.meta['og:url']} != {u}")
        if p.meta.get("og:image", "").startswith("http") and not p.meta["og:image"].startswith(HOST + "/"):
            F(f"{w}: og:image off host {p.meta['og:image']}")
        types = ld_types(p.ld, fails, w)
        missing = NEEDS[k] - types
        if missing: F(f"{w}: JSON-LD missing {sorted(missing)} (has {sorted(types)})")
        if "mcp.kymatalabs.com" in body: F(f"{w}: names the old host")
        for href in p.hrefs:
            if href.startswith("/") and not href.startswith("//"):
                seen_links.add(href.split("#")[0].split("?")[0] or "/")
    for t, n in titles.items():
        if n > 1: F(f"duplicate title x{n}: {t}")
    for d, n in descs.items():
        if n > 1: F(f"duplicate description x{n}: {d[:80]}")
    checked = {urllib.parse.urlsplit(u).path or "/" for u in rest + pick}
    prefetch([base + l for l in seen_links - checked])
    for link in sorted(seen_links - checked):
        if link.endswith((".txt", ".xml", ".json", ".svg", ".png", ".html")) and link != "/privacy.html":
            continue
        try:
            s, h, _ = cached(base + link)
        except (urllib.error.URLError, OSError) as e:
            F(f"internal link {link}: fetch failed ({e})"); continue
        if s >= 400 or (300 <= s < 400 and link.startswith("/s/")):
            F(f"internal link {link} -> {s}")

    print(json.dumps({"urls_in_sitemap": len(urls), "pages_checked": dict(counts), "internal_links_checked": len(seen_links - checked),
                      "failures": len(fails), "warnings": len(warns)}))
    for x in fails: print("FAIL", x)
    for x in warns[:40]: print("WARN", x)
    sys.exit(1 if fails else 0)


def html_unescape(s):
    import html as h
    return h.unescape(s)


if __name__ == "__main__":
    main()
