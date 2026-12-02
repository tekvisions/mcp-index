"""Submit changed MCP Index URLs to IndexNow after a verified promotion.

Runs only as a best-effort step after publish_release.py promotes and verifies
production. Reads the promoted package's own sitemap, which lists only indexable pages,
and submits the URLs whose lastmod falls within WINDOW_HOURS of the snapshot (noindex
pages are never announced). --all submits the whole sitemap once, at launch. Never
fails the release. The key file is shipped as a static asset.
"""
import argparse, datetime, json, pathlib, sys, time, urllib.error, urllib.request

HOST = "getmcpindex.com"
KEY = "061be3a140873a0279322a63c48f10ef"
ENDPOINT = "https://api.indexnow.org/indexnow"
WINDOW_HOURS = 48
MAX_URLS = 10000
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
    a = p.parse_args()
    static = pathlib.Path(a.package) / ".vercel/output/static"
    data = json.loads((static / "data.json").read_text())
    if (static / f"{KEY}.txt").read_text().strip() != KEY:
        raise SystemExit("indexnow: key file missing from package")
    urls = changed_urls(sitemap_entries(static), data["generated_at"], a.all)
    if HOLD.exists():
        print(f"indexnow: held ({len(urls)} urls) until LAUNCH_HOLD is removed")
        return
    if a.dry_run:
        print(json.dumps({"urls": len(urls), "sample": urls[:3]}))
        return
    status = submit(urls)
    print(f"indexnow: submitted {len(urls)} urls -> {status}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # best effort; never block a verified release
        print(f"indexnow: skipped ({type(e).__name__}: {e})", file=sys.stderr)
    sys.exit(0)
