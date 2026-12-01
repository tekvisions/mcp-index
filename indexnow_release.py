"""Submit changed MCP Index URLs to IndexNow after a verified promotion.

Runs only as a best-effort step after publish_release.py promotes and verifies
production. Reads the promoted package (not the legacy sitemap), submits the home
page plus servers whose registry update falls within WINDOW_HOURS of the snapshot,
and never fails the release. The key file is shipped as a static asset.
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


def changed_urls(data):
    now = datetime.datetime.fromisoformat(data["generated_at"])
    urls = [f"https://{HOST}/"]
    for x in data.get("servers", []):
        stamp = x.get("updated_at")
        if not stamp or not isinstance(x.get("slug"), str):
            continue
        age = (now - datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))).total_seconds() / 3600
        if 0 <= age <= WINDOW_HOURS:
            urls.append(f"https://{HOST}/s/{x['slug']}")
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
    a = p.parse_args()
    static = pathlib.Path(a.package) / ".vercel/output/static"
    data = json.loads((static / "data.json").read_text())
    if (static / f"{KEY}.txt").read_text().strip() != KEY:
        raise SystemExit("indexnow: key file missing from package")
    urls = changed_urls(data)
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
