"""Append one dated growth snapshot to docs/growth/ledger.json. Read-only; no deploys.

Records what is observable for free: the public snapshot/sitemap/llms surfaces and,
when the project is queryable, Vercel request counts by bot category for the last
24h. Without Observability access the Vercel block records the API's refusal
instead of guessing numbers.

  python scripts/growth_snapshot.py            # append today's entry
  python scripts/growth_snapshot.py --dry-run  # print it only
"""
import argparse, datetime, json, pathlib, re, shutil, subprocess, urllib.request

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


def vercel_bots():
    cli = shutil.which("vercel")
    if not cli:
        return {"status": "unavailable", "reason": "vercel CLI not installed"}
    cmd = [cli, "metrics", "vercel.request.count", "-p", "mcp-index", "--since", "1d", "--group-by", "bot_category",
           "--scope", "techtalevisions-projects", "-F", "json", "--token", "dummy"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env={"VERCEL_TELEMETRY_DISABLED": "1", **__import__("os").environ})
    try:
        body = json.loads(p.stdout[p.stdout.index("{"):])
    except ValueError:
        return {"status": "error", "reason": (p.stderr or p.stdout)[-300:]}
    if "error" in body:
        return {"status": "unavailable", "reason": body["error"].get("code"), "message": body["error"].get("message")}
    totals = {}
    for row in body.get("data", []):
        key = row.get("bot_category") or "none"
        totals[key] = totals.get(key, 0) + (row.get("value") or row.get("vercel.request.count") or 0)
    return {"status": "ok", "window": "24h", "by_bot_category": totals}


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
