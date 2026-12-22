"""Submit changed MCP Index URLs to IndexNow after a verified promotion.

Runs only as a best-effort step after publish_release.py promotes and verifies
production. Reads the promoted package's own sitemap, which lists only indexable pages,
and submits the URLs whose lastmod falls within WINDOW_HOURS of the snapshot (noindex
pages are never announced). --all submits the whole sitemap once, at launch. Never
fails the release. The key file is shipped as a static asset.

At most DAILY_CAP URLs go out per day (Niko's rule: 100 per site per day), and a URL is
sent again only when its content hash changed. --state keeps {url: {"h": hash, "d": day}}
between runs, so a backlog drains over the following days: home first, then product hubs,
then other hubs and guides, then server pages in sitemap (demand) order, catalog pages last.
"""
import argparse, datetime, hashlib, json, pathlib, sys, time, urllib.error, urllib.request

HOST = "getmcpindex.com"
KEY = "061be3a140873a0279322a63c48f10ef"
ENDPOINT = "https://api.indexnow.org/indexnow"
WINDOW_HOURS = 48
MAX_URLS = 10000  # candidates read from the sitemap
DAILY_CAP = 100  # URLs actually submitted per day
TRUST = ("/about/", "/advertising/", "/contact/", "/corrections/", "/editorial-policy/", "/privacy/", "/terms/")
# While this file exists the new host is not announced to search engines: launch
# waits for the live SEO/AEO/GEO audit. Delete it to launch.
HOLD = pathlib.Path(__file__).resolve().parent / "LAUNCH_HOLD"


def sitemap_entries(static):
    """(url, lastmod) for every <url> in the package's sitemap files (index or single)."""
    import xml.etree.ElementTree as ET
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    out = []
    for f in sorted(static.glob("sitemap*.xml")):
        for u in ET.parse(f).iter(ns + "url"):
            out.append((u.findtext(ns + "loc"), u.findtext(ns + "lastmod") or ""))
    return out


def changed_urls(entries, generated_at, everything=False):
    day = datetime.datetime.fromisoformat(generated_at).date()
    urls = []
    for loc, mod in entries:
        if not loc or not loc.startswith(f"https://{HOST}/"):
            continue
        try:
            age = (day - datetime.date.fromisoformat(mod[:10])).days
        except ValueError:
            continue
        if everything or 0 <= age * 24 <= WINDOW_HOURS:
            urls.append(loc)
    return urls[:MAX_URLS]


def _rank(url):
    path = url.split(HOST, 1)[-1] or "/"
    if path == "/":
        return 0
    if path == "/best-mcp-servers/" or (path.startswith("/servers/") and path != "/servers/"):
        return 1
    if path.startswith("/s/"):
        return 3
    if path in TRUST:
        return 4
    if path.startswith("/catalog/"):
        return 5
    return 2


def content_hashes(package, urls):
    """sha256 per URL: static HTML from the package, packed detail pages from the shard indexes."""
    from release_pipeline import load_pages, ReleaseError
    out_dir = pathlib.Path(package) / ".vercel/output"
    static = out_dir / "static"
    try:
        packed = load_pages(out_dir)
    except (ReleaseError, OSError, ValueError):
        packed = {}
    hashes = {}
    for url in urls:
        path = url.split(HOST, 1)[-1] or "/"
        if path.startswith("/s/"):
            row = packed.get(path[3:].strip("/"))
            if row and row.get("sha256"):
                hashes[url] = row["sha256"]
            continue
        f = static / path.lstrip("/") / "index.html" if path.endswith("/") else static / path.lstrip("/")
        if f.is_file():
            hashes[url] = hashlib.sha256(f.read_bytes()).hexdigest()
    return hashes


def select(urls, state, hashes, today, cap=DAILY_CAP):
    """Changed URLs only (hash differs from the last one sent), never-sent and oldest-sent first within each rank.
    URLs already sent today count against the cap, so a second run the same day cannot exceed it. A URL with no
    readable page in the package is keyed "?" and so goes out once."""
    cap -= sum(1 for v in state.values() if v.get("d") == today)
    if cap <= 0:
        return []
    pending = [(i, u) for i, u in enumerate(urls) if (state.get(u) or {}).get("h") != hashes.get(u, "?")]
    pending.sort(key=lambda p: (_rank(p[1]), (state.get(p[1]) or {}).get("d", ""), p[0]))
    return [u for _, u in pending[:cap]]


def record(state, urls, hashes, today):
    for u in urls:
        state[u] = {"h": hashes.get(u, "?"), "d": today}


def submit(urls, opener=urllib.request.urlopen):
    body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt", "urlList": urls}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "mcp-index-indexnow/1.0"})
    for attempt in range(3):
        try:
            with opener(req, timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                return e.code
        except OSError as e:
            print(f"indexnow: {type(e).__name__}", file=sys.stderr)
        time.sleep(15 * (attempt + 1))
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--package", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--all", action="store_true", help="submit every sitemap URL (launch)")
    p.add_argument("--state", help="JSON file of URLs already sent (kept between runs by the workflow cache)")
    a = p.parse_args()
    static = pathlib.Path(a.package) / ".vercel/output/static"
    data = json.loads((static / "data.json").read_text())
    if (static / f"{KEY}.txt").read_text().strip() != KEY:
        raise SystemExit("indexnow: key file missing from package")
    candidates = changed_urls(sitemap_entries(static), data["generated_at"], a.all)
    state_file = pathlib.Path(a.state) if a.state else None
    state = json.loads(state_file.read_text()) if state_file and state_file.is_file() else {}
    hashes = content_hashes(a.package, candidates)
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    urls = select(candidates, state, hashes, today)
    if HOLD.exists():
        print(f"indexnow: held ({len(urls)} urls) until LAUNCH_HOLD is removed")
        return
    if a.dry_run:
        print(json.dumps({"urls": len(urls), "sample": urls[:3]}))
        return
    if not urls:
        print(f"indexnow: nothing changed to send ({len(candidates)} candidates)")
        return
    status = submit(urls)
    print(f"indexnow: submitted {len(urls)} of {len(candidates)} candidate urls (cap {DAILY_CAP}/day) -> {status}")
    if status in (200, 202) and state_file:
        record(state, urls, hashes, today)
        state_file.write_text(json.dumps(state, separators=(",", ":")))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # best effort; never block a verified release
        print(f"indexnow: skipped ({type(e).__name__}: {e})", file=sys.stderr)
    sys.exit(0)
