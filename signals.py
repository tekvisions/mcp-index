"""Popularity signals for listed servers: GitHub repository facts and npm downloads.

Best effort by design. Runs as its own workflow step before the build; any failure
leaves a valid (possibly empty) signals file and exit code 0, so the release never
depends on GitHub or npm being up. Results are cached for CACHE_DAYS and refreshed
within daily caps. Every value carries the date it was fetched.

GitHub: GraphQL, 100 repositories per request, using the workflow's GITHUB_TOKEN.
npm:    api.npmjs.org last-week downloads (bulk for unscoped names, single for scoped).
"""
import argparse, concurrent.futures, datetime, gzip, json, os, pathlib, re, sys, urllib.parse, urllib.request

CACHE_DAYS = 7
GITHUB_BATCH = 100
GITHUB_CAP = 40000
NPM_BULK = 128
SCOPED_CAP = 4000
WORKERS = 8
INDEXABLE_DAYS = 120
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


def fetch_npm(packages, get, scoped_cap=SCOPED_CAP):
    out = {}
    pkgs = [p for p in dict.fromkeys(packages) if isinstance(p, str) and _NPM.fullmatch(p)]
    plain = [p for p in pkgs if not p.startswith("@")]
    scoped = [p for p in pkgs if p.startswith("@")][:scoped_cap]
    for start in range(0, len(plain), NPM_BULK):
        batch = plain[start:start + NPM_BULK]
        try:
            body = get("https://api.npmjs.org/downloads/point/last-week/" + ",".join(batch)) or {}
        except Exception:
            continue
        if len(batch) == 1 and "downloads" in body:
            body = {batch[0]: body}
        for p in batch:
            row = body.get(p)
            if isinstance(row, dict) and isinstance(row.get("downloads"), int):
                out[p] = row["downloads"]
    def one(p):
        try:
            row = get("https://api.npmjs.org/downloads/point/last-week/" + urllib.parse.quote(p, safe="@/")) or {}
        except Exception:
            return p, None
        return p, row.get("downloads") if isinstance(row.get("downloads"), int) else None
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as ex:
        for p, n in ex.map(one, scoped):
            if n is not None:
                out[p] = n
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
    due_pkgs = sorted((p for p in pkgs if p not in npm or _stale(npm[p], today)), key=lambda p: (-stars.get(p, 0), p))
    for p, weekly in fetch_npm(due_pkgs, get, scoped_cap).items():
        npm[p] = dict(npm.get(p) or {}, weekly=weekly, fetched=stamp)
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
    body = {"schema_version": 1, "generated_at": now.isoformat(timespec="seconds"), "sources": {"github": "api.github.com/graphql", "npm": "api.npmjs.org last-week downloads"}, "servers": per}
    pathlib.Path(out_path).write_bytes(gzip.compress(json.dumps(body, separators=(",", ":")).encode(), mtime=0))
    print(f"signals: {sum(1 for v in per.values() if 'github' in v)} with GitHub facts, {sum(1 for v in per.values() if 'npm_weekly' in v)} with npm downloads", file=sys.stderr)
    return 0


def rows_from_capture(capture, now=None):
    """Active records updated within INDEXABLE_DAYS (the servers that get pages)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    src = json.loads((pathlib.Path(capture) / "records.json").read_text())["servers"]
    rows = []
    for it in src:
        s, meta = it.get("server") or {}, (it.get("_meta") or {}).get("io.modelcontextprotocol.registry/official") or {}
        if meta.get("status") != "active":
            continue
        stamp = meta.get("updatedAt") or meta.get("publishedAt")
        try:
            if (now - datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))).days > INDEXABLE_DAYS:
                continue
        except (AttributeError, ValueError):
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
