"""Append one dated growth snapshot to docs/growth/ledger.json. Read-only; no deploys.

Records what is observable for free: the public snapshot/sitemap/llms surfaces and,
when the project is queryable, Vercel request counts by bot category for the last
24h. Without Observability access the Vercel block records the API's refusal
instead of guessing numbers.

  python scripts/growth_snapshot.py            # append today's entry
  python scripts/growth_snapshot.py --dry-run  # print it only
"""
import argparse, datetime, json, os, pathlib, re, shutil, subprocess, urllib.error, urllib.request

SITE = "https://mcp.kymatalabs.com"
LEDGER = pathlib.Path(__file__).resolve().parents[1] / "docs/growth/ledger.json"


def get(path):
    with urllib.request.urlopen(urllib.request.Request(SITE + path, headers={"User-Agent": "mcp-index-growth-snapshot/1.0"}), timeout=60) as r:
        return r.status, r.read().decode("utf-8", "replace")


def site_surfaces():
    out = {}
    _, snap = get("/snapshot.json")
    s = json.loads(snap)
    out["snapshot"] = {k: s.get(k) for k in ("captured_at", "search_records", "source_records", "route_states")}
    _, index = get("/sitemap.xml")
    maps = re.findall(r"<loc>([^<]+)</loc>", index)
    total, lastmod = 0, 0
    for m in (maps if "<sitemapindex" in index else []):
        _, body = get(m.replace(SITE, ""))
        total += body.count("<url>")
        lastmod += body.count("<lastmod>")
    out["sitemap"] = {"urls": total or index.count("<url>"), "with_lastmod": lastmod}
    for path in ("/llms.txt", "/llms-full.txt", "/robots.txt"):
        try:
            code, body = get(path)
            out[path] = {"status": code, "bytes": len(body)}
        except urllib.error.HTTPError as e:
            out[path] = {"status": e.code}
    return out


def vercel_query(cli, group):
    cmd = [cli, "--scope", "techtalevisions-projects", "--token", "dummy", "metrics", "vercel.request.count",
           "-p", "mcp-index", "--since", "1d", "--group-by", group, "-n", "25", "--json"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env={**os.environ, "VERCEL_TELEMETRY_DISABLED": "1"})
    out = p.stdout
    try:
        body = json.loads(out[out.index("{"):])
    except ValueError:
        return {"status": "error", "reason": (p.stderr or out)[-300:]}
    if "error" in body:
        return {"status": "unavailable", "reason": body["error"].get("code"), "message": body["error"].get("message")}
    rows = body.get("summary") or body.get("data") or []
    totals = {}
    for row in rows:
        key = row.get(group) or "(none)"
        totals[key] = totals.get(key, 0) + int(row.get("vercel_request_count_count") or 0)
    return {"status": "ok", "window": "24h", "by_" + group: totals}


def vercel_bots():
    """24h request counts. Needs Vercel CLI >= 68 (older CLIs get payment_required for
    this project); the dimension is camelCase. The free tier only serves the last 24h,
    so run once a day at about the same UTC hour. Empty botCategory = not a known bot
    (humans plus their asset requests)."""
    cli = os.environ.get("VERCEL_CLI") or shutil.which("vercel")
    if not cli:
        return {"status": "unavailable", "reason": "vercel CLI not installed (need >= 68)"}
    result = vercel_query(cli, "botCategory")
    if result.get("status") == "ok":
        result["top_bots"] = vercel_query(cli, "botName").get("by_botName")
    return result


def main():
    a = argparse.ArgumentParser(); a.add_argument("--dry-run", action="store_true"); args = a.parse_args()
    entry = {"taken_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
             "site": site_surfaces(), "vercel_requests": vercel_bots()}
    if args.dry_run:
        print(json.dumps(entry, indent=2)); return
    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"schema_version": 1, "entries": []}
    ledger["entries"].append(entry)
    LEDGER.write_text(json.dumps(ledger, indent=2) + "\n")
    print(json.dumps(entry, indent=2))


if __name__ == "__main__":
    main()
