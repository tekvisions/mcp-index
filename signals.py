"""Popularity signals for listed servers: GitHub repository facts and npm downloads.

Best effort by design. Runs as its own workflow step before the build; any failure
leaves a valid (possibly empty) signals file and exit code 0, so the release never
depends on GitHub or npm being up. Results are cached for CACHE_DAYS and refreshed
within daily caps. Every value carries the date it was fetched.

GitHub: GraphQL, 100 repositories per request, using the workflow's GITHUB_TOKEN.
npm:    api.npmjs.org daily download ranges summed into 12 complete weeks (bulk for unscoped names,
        single for scoped); the latest week is the weekly figure.
"""
import argparse, concurrent.futures, datetime, gzip, json, os, pathlib, re, sys, urllib.parse, urllib.request

CACHE_DAYS = 7
GITHUB_BATCH = 100
GITHUB_CAP = 40000
NPM_BULK = 128
SCOPED_CAP = 4000
WORKERS = 8
INDEXABLE_DAYS = 120
RECENCY_DAYS = 30
MIN_DESCRIPTION = 40
_SEG = re.compile(r"[A-Za-z0-9._-]{1,100}")
_NPM = re.compile(r"(@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]{0,213}")


def github_repo(url):
    if not isinstance(url, str):
        return None
    try:
        u = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return None
    if u.scheme not in ("https", "http") or (u.hostname or "").lower() not in ("github.com", "www.github.com"):
        return None
    parts = [p for p in u.path.split("/") if p]
    if len(parts) < 2:
        return None
    owner, name = parts[0], re.sub(r"\.git$", "", parts[1])
    if not (_SEG.fullmatch(owner) and _SEG.fullmatch(name)):
        return None
    return f"{owner}/{name}".lower()


def fetch_github(repos, post):
    out = {}
    repos = list(repos)
    for start in range(0, len(repos), GITHUB_BATCH):
        batch = repos[start:start + GITHUB_BATCH]
        fields = "stargazerCount forkCount pushedAt isArchived licenseInfo { spdxId }"
        query = "query {\n" + "\n".join(
            f'  r{i}: repository(owner: "{r.split("/")[0]}", name: "{r.split("/")[1]}") {{ {fields} }}' for i, r in enumerate(batch)) + "\n}"
        try:
            data = (post(query) or {}).get("data") or {}
        except Exception as e:  # a failed batch is skipped; the cache keeps older values
            print(f"signals: github batch skipped ({type(e).__name__})", file=sys.stderr)
            continue
        for i, repo in enumerate(batch):
            node = data.get(f"r{i}")
            if not isinstance(node, dict) or not isinstance(node.get("stargazerCount"), int):
                continue
            lic = (node.get("licenseInfo") or {}).get("spdxId")
            out[repo] = {"stars": node["stargazerCount"], "forks": int(node.get("forkCount") or 0),
                         "pushed_at": (node.get("pushedAt") or "")[:10] or None, "archived": bool(node.get("isArchived")),
                         "license": lic if isinstance(lic, str) and lic not in ("NOASSERTION", "") else None}
    return out


WEEKS = 12


def weeks_from_daily(rows, end):
    """WEEKS weekly totals ending on `end` (oldest first) from npm's daily rows; absent days count 0."""
    e = datetime.date.fromisoformat(end)
    by_day = {r.get("day"): r.get("downloads") for r in rows or [] if isinstance(r, dict) and isinstance(r.get("downloads"), int)}
    days = [(e - datetime.timedelta(days=WEEKS * 7 - 1 - i)).isoformat() for i in range(WEEKS * 7)]
    return [sum(by_day.get(d, 0) for d in days[w * 7:(w + 1) * 7]) for w in range(WEEKS)]


def fetch_npm(packages, get, scoped_cap=SCOPED_CAP, end=None):
    """{package: {"weekly", "weeks", "through"}} from npm's daily download ranges: WEEKS complete weeks
    ending yesterday (UTC). One request covers 128 unscoped names; scoped names cost one each."""
    end = end or (datetime.datetime.now(datetime.timezone.utc).date() - datetime.timedelta(days=1)).isoformat()
    start = (datetime.date.fromisoformat(end) - datetime.timedelta(days=WEEKS * 7 - 1)).isoformat()
    base = f"https://api.npmjs.org/downloads/range/{start}:{end}/"
    out = {}
    def keep(p, row):
        if isinstance(row, dict) and isinstance(row.get("downloads"), list):
            weeks = weeks_from_daily(row["downloads"], end)
            out[p] = {"weekly": weeks[-1], "weeks": weeks, "through": end}
    pkgs = [p for p in dict.fromkeys(packages) if isinstance(p, str) and _NPM.fullmatch(p)]
    plain = [p for p in pkgs if not p.startswith("@")]
    scoped = [p for p in pkgs if p.startswith("@")][:scoped_cap]
    for i in range(0, len(plain), NPM_BULK):
        batch = plain[i:i + NPM_BULK]
        try:
            body = get(base + ",".join(batch)) or {}
        except Exception:
            continue
        if len(batch) == 1 and "downloads" in body:
            body = {batch[0]: body}
        for p in batch:
            keep(p, body.get(p))
    def one(p):
        try:
            return p, get(base + urllib.parse.quote(p, safe="@/")) or {}
        except Exception:
            return p, None
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as ex:
        for p, row in ex.map(one, scoped):
            keep(p, row)
    return out


def _stale(entry, today, days=CACHE_DAYS):
    try:
        return (today - datetime.date.fromisoformat(entry["fetched"])).days >= days
    except (KeyError, TypeError, ValueError):
        return True


def refresh(rows, cache, post, get, now=None, github_cap=GITHUB_CAP, scoped_cap=SCOPED_CAP):
    today = (now or datetime.datetime.now(datetime.timezone.utc)).date()
    stamp = today.isoformat()
    gh = dict(cache.get("github") or {})
    npm = dict(cache.get("npm") or {})
    repos = sorted({r for r in (github_repo(x.get("repository")) for x in rows) if r})
    due = [r for r in repos if r not in gh or _stale(gh[r], today)][:github_cap]
    for repo, facts in fetch_github(due, post).items():
        gh[repo] = dict(facts, fetched=stamp)
    pkgs = sorted({(x.get("pkg_ids") or {}).get("npm") for x in rows} - {None})
    # Scoped packages cost one request each and are capped per run, so fetch the
    # ones whose repositories have the most stars first; alphabetical order starved
    # late names such as @playwright/mcp.
    stars = {}
    for x in rows:
        p = (x.get("pkg_ids") or {}).get("npm")
        s = (gh.get(github_repo(x.get("repository")) or "") or {}).get("stars") or 0
        if p:
            stars[p] = max(stars.get(p, 0), s)
    due_pkgs = sorted((p for p in pkgs if p not in npm or _stale(npm[p], today) or "weeks" not in npm[p]), key=lambda p: (-stars.get(p, 0), p))
    end = (today - datetime.timedelta(days=1)).isoformat()
    for p, got in fetch_npm(due_pkgs, get, scoped_cap, end).items():
        npm[p] = dict(npm.get(p) or {}, **got, fetched=stamp)
    # Two servers claiming one package: the package's own mcpName (the field the
    # registry verifies at publish) decides which one its downloads belong to.
    for p in contested(rows):
        if p in npm and ("owner" not in npm[p] or _stale(npm[p], today)):
            npm[p]["owner"] = npm_owner(p, get)
    return {"github": gh, "npm": npm}


def contested(rows):
    claims = {}
    for x in rows:
        p = (x.get("pkg_ids") or {}).get("npm")
        if p:
            claims.setdefault(p, set()).add(x.get("name"))
    return sorted(p for p, names in claims.items() if len(names) > 1)


def npm_owner(package, get):
    """mcpName from the package's latest manifest, or "" when it has none."""
    try:
        body = get("https://registry.npmjs.org/" + urllib.parse.quote(package, safe="@/") + "/latest") or {}
    except Exception:
        return None
    return body.get("mcpName") if isinstance(body.get("mcpName"), str) else ""


def per_server(rows, cache):
    out = {}
    for x in rows:
        entry = {}
        repo = github_repo(x.get("repository"))
        if repo and repo in cache["github"]:
            entry["github"] = dict(cache["github"][repo])
        p = (x.get("pkg_ids") or {}).get("npm")
        npm = cache["npm"].get(p) if p else None
        # contested packages carry "owner"; unknown (None) or another name means no attribution
        if npm and ("owner" not in npm or npm["owner"] == x.get("name")):
            entry["npm_weekly"] = cache["npm"][p]["weekly"]
            entry["npm_fetched"] = cache["npm"][p]["fetched"]
            if isinstance(cache["npm"][p].get("weeks"), list):
                entry["npm_weeks"] = cache["npm"][p]["weeks"]
                entry["npm_through"] = cache["npm"][p].get("through")
        if entry:
            out[x["name"]] = entry
    return out


def _http_post(token):
    def post(query):
        req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": query}).encode(), method="POST",
                                     headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "mcp-index-signals/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    return post


def _http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "mcp-index-signals/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def load(path):
    try:
        return json.loads(gzip.decompress(pathlib.Path(path).read_bytes()))
    except (OSError, ValueError):
        return {"github": {}, "npm": {}}


def run(rows, cache_path, out_path, post, get, now=None):
    """Always writes a valid signals file and returns 0."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cache = load(cache_path)
    try:
        cache = refresh(rows, cache, post, get, now=now)
    except Exception as e:
        print(f"signals: refresh failed ({type(e).__name__}); using cache", file=sys.stderr)
    per = per_server(rows, cache)
    pathlib.Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(cache_path).write_bytes(gzip.compress(json.dumps(cache, separators=(",", ":")).encode(), mtime=0))
    body = {"schema_version": 1, "generated_at": now.isoformat(timespec="seconds"), "sources": {"github": "api.github.com/graphql", "npm": "api.npmjs.org daily download ranges, 12 complete weeks"}, "servers": per}
    pathlib.Path(out_path).write_bytes(gzip.compress(json.dumps(body, separators=(",", ":")).encode(), mtime=0))
    print(f"signals: {sum(1 for v in per.values() if 'github' in v)} with GitHub facts, {sum(1 for v in per.values() if 'npm_weekly' in v)} with npm downloads", file=sys.stderr)
    return 0


def _days_old(stamp, now):
    try:
        parsed = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError, TypeError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return (now - parsed.astimezone(datetime.timezone.utc)).total_seconds() / 86400


def head_candidate(server):
    """Registry-record bar for a Head page: repository URL, a package or remote, and a real description.

    Same structural checks as release_pipeline.indexable_extra. It does not decide index_tier.
    """
    repo = server.get("repository") if isinstance(server, dict) else None
    url = repo.get("url") if isinstance(repo, dict) else None
    if not isinstance(url, str) or not url.strip().lower().startswith(("http://", "https://")):
        return False
    if not (server.get("packages") or server.get("remotes")):
        return False
    desc = server.get("description")
    return isinstance(desc, str) and len(desc.strip()) >= MIN_DESCRIPTION


def signal_candidate(server, meta, now):
    """Listed records and Head candidates. Tail-only records are not fetched."""
    if not isinstance(server, dict) or not isinstance(meta, dict) or meta.get("status") != "active":
        return False
    days = _days_old(meta.get("updatedAt") or meta.get("publishedAt"), now)
    if days is None or days > INDEXABLE_DAYS:
        return False
    if days <= RECENCY_DAYS:
        return True
    return head_candidate(server)


def rows_from_capture(capture, now=None):
    """Listed servers and Head candidates. Tail-only records are skipped.

    A registry_collect capture stores records.json. A mirror export stores the same
    document as data.json.
    """
    now = now or datetime.datetime.now(datetime.timezone.utc)
    root = pathlib.Path(capture)
    path = root / "records.json"
    if not path.is_file():
        path = root / "data.json"
    src = json.loads(path.read_text())["servers"]
    rows = []
    for it in src:
        s, meta = it.get("server") or {}, (it.get("_meta") or {}).get("io.modelcontextprotocol.registry/official") or {}
        if not signal_candidate(s, meta, now):
            continue
        repo = (s.get("repository") or {}).get("url") if isinstance(s.get("repository"), dict) else None
        npm = next((p.get("identifier") for p in (s.get("packages") or []) if isinstance(p, dict) and p.get("registryType") == "npm"), None)
        rows.append({"name": s.get("name"), "repository": repo, "pkg_ids": {"npm": npm} if npm else {}})
    return rows


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--capture", required=True); a.add_argument("--cache", required=True); a.add_argument("--out", required=True)
    args = a.parse_args()
    token = os.environ.get("GITHUB_TOKEN", "")
    post = _http_post(token) if token else (lambda q: (_ for _ in ()).throw(RuntimeError("no GITHUB_TOKEN")))
    try:
        rows = rows_from_capture(args.capture)
    except Exception as e:
        print(f"signals: no capture ({type(e).__name__})", file=sys.stderr); rows = []
    sys.exit(run(rows, args.cache, args.out, post, _http_get))
