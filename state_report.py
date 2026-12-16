"""Weekly "State of the MCP registry" report, built in the daily release.

Every figure comes from the completed registry traversal (the listed rows and the
dated counts the pipeline already computes), the persisted route history (the
first complete capture that saw each server identity) and the npm download
signals. Nothing is estimated. One report is kept per ISO week: the latest build
in a week replaces that week's report, and earlier weeks stay frozen in
.catalog-state.json.gz, so each weekly permalink keeps the numbers it was cited with.

File budget: one HTML page per week plus two downloads (JSON and CSV) that hold
every week. The release caps total files (release_pipeline.MAX_FILES).
"""
import collections, csv, datetime, io, json, pathlib, re

import hubs
import shell
from hubs import esc, clamp, page

SITE = "https://getmcpindex.com"
BASE = "/state-of-mcp/"
SOURCE = "https://registry.modelcontextprotocol.io/v0.1/servers (latest versions, complete cursor traversal)"
# Route history before this Monday holds the initial bulk imports (Nov 6–8 and the
# Nov 25 collection-scope change), not new servers, so the weekly trend starts here.
TREND_START = "2026-11-30"
TREND_WEEKS = 12  # bars shown in the chart; the JSON keeps the whole series
TOP_N = 10
MIN_GROWTH_BASE = 1000  # npm downloads in the prior week before a growth rate is shown
MAX_WEEKS = 260
WEEK_RE = re.compile(r"^\d{4}-w\d{2}$")
PACKAGE_LABELS = {"npm": "npm", "pypi": "PyPI", "oci": "Docker (OCI)", "nuget": "NuGet", "mcpb": "MCP bundle (mcpb)", "cargo": "Cargo"}


def week_key(day):
    y, w, _ = datetime.date.fromisoformat(day[:10]).isocalendar()
    return f"{y}-w{w:02d}"


def week_bounds(key):
    y, w = key.split("-w")
    start = datetime.date.fromisocalendar(int(y), int(w), 1)
    return start.isoformat(), (start + datetime.timedelta(days=6)).isoformat()


def _first_seen_by_week(routes):
    out = collections.Counter()
    for row in (routes or {}).values():
        at = row.get("first_complete_capture") if isinstance(row, dict) else None
        if isinstance(at, str) and len(at) >= 10 and at[:10] >= TREND_START:
            out[week_key(at)] += 1
    return out


def _pkg(x):
    return (x.get("pkg_ids") or {}).get("npm") or x["name"]


def compute(data, routes):
    day = data["generated_date"]
    key = week_key(day)
    start, end = week_bounds(key)
    rows = data["servers"]
    listed = len(rows)

    seen = _first_seen_by_week(routes)
    trend, w = [], week_key(TREND_START)
    while w <= key:
        s, _ = week_bounds(w)
        trend.append({"week": w, "week_start": s, "count": seen.get(w, 0), "partial": w == key})
        w = week_key((datetime.date.fromisoformat(s) + datetime.timedelta(days=7)).isoformat())
    prior = trend[-2]["count"] if len(trend) > 1 else None

    tr = collections.Counter("Remote (hosted)" if x.get("transport") == "Remote" else "Local (stdio)" if x.get("transport") == "Local" else "Not declared" for x in rows)
    transports = {k: tr[k] for k in ("Local (stdio)", "Remote (hosted)", "Not declared")}

    pk = collections.Counter()
    for x in rows:
        regs = [r for r in (x.get("registries") or []) if r != "hosted"]
        if regs:
            for r in regs:
                pk[PACKAGE_LABELS.get(r, r)] += 1
        elif "hosted" in (x.get("registries") or []):
            pk["Remote endpoint only"] += 1
        else:
            pk["None declared"] += 1
    package_types = [[k, n] for k, n in sorted(pk.items(), key=lambda kv: (-kv[1], kv[0]))]

    cats = collections.Counter(x.get("category") or "Other" for x in rows)
    top_categories = [[c, n] for c, n in sorted(cats.items(), key=lambda kv: (-kv[1], kv[0]))]

    downloads, used = [], set()
    for x in sorted((r for r in rows if isinstance(r.get("npm_weekly"), int) and r["npm_weekly"] > 0), key=lambda r: (-r["npm_weekly"], r["name"])):
        if _pkg(x) in used:
            continue
        used.add(_pkg(x))
        downloads.append({"slug": x["slug"], "title": hubs.dn(x), "name": x["name"], "npm_package": _pkg(x), "weekly_downloads": x["npm_weekly"]})
        if len(downloads) == TOP_N:
            break

    growth, used = [], set()
    for x in rows:
        wk = x.get("npm_weeks")
        if not (isinstance(wk, list) and len(wk) >= 2 and all(type(n) is int for n in wk[-2:])):
            continue
        before, last = wk[-2], wk[-1]
        if before < MIN_GROWTH_BASE or last <= before or _pkg(x) in used:
            continue
        used.add(_pkg(x))
        growth.append({"slug": x["slug"], "title": hubs.dn(x), "name": x["name"], "npm_package": _pkg(x), "prior_week": before, "last_week": last,
                       "growth_pct": round(100 * (last - before) / before, 1)})
    growth.sort(key=lambda g: (-g["growth_pct"], -g["last_week"], g["name"]))
    through = collections.Counter(x.get("npm_through") for x in rows if x.get("npm_through"))

    return {"schema_version": 1, "week": key, "week_start": start, "week_end": end,
            "snapshot": data["generated_at"], "snapshot_date": day, "source": SOURCE,
            "registry_records": data["registry_records"], "listed": listed,
            "outside_window": data["outside_window_count"], "deprecated": data["deprecated_count"], "deleted": data["deleted_count"],
            "versions_published_last_7_days": data["new_this_week"],
            "new_identities": {"this_week": seen.get(key, 0), "prior_week": prior},
            "weekly_new_identities": trend,
            "transports": transports, "package_types": package_types, "top_categories": top_categories,
            "most_downloaded": downloads, "fastest_growing": growth[:TOP_N],
            "fastest_growing_min_prior_week": MIN_GROWTH_BASE,
            "npm_week_ending": through.most_common(1)[0][0] if through else None}


def merge(prior, report):
    """Past weeks stay as they were; this week's report replaces any earlier build of the same week."""
    out = {}
    for k, v in (prior or {}).items() if isinstance(prior, dict) else ():
        if isinstance(k, str) and WEEK_RE.match(k) and isinstance(v, dict) and v.get("week") == k and k != report["week"]:
            out[k] = v
    out[report["week"]] = report
    return {k: out[k] for k in sorted(out)[-MAX_WEEKS:]}


# ── rendering ───────────────────────────────────────────────────────────────

def _pct(n, d):
    return f"{100 * n / d:.1f}%" if d else "0.0%"


def _week_label(r):
    y, w = r["week"].split("-w")
    return f"week {int(w)} of {y}"


def _range(r):
    a, b = datetime.date.fromisoformat(r["week_start"]), datetime.date.fromisoformat(r["week_end"])
    left = a.strftime("%b ") + str(a.day)
    right = (b.strftime("%b ") if b.month != a.month else "") + str(b.day)
    return f"{left}–{right}, {b.year}"


def _n(v):
    return f"{v:,}" if isinstance(v, int) else "—"


def _bars(pairs, total, cls=""):
    top = max([n for _, n in pairs] or [1]) or 1
    return (f'<div class="sr-bars{cls}">' + "".join(
        f'<div class="sr-bar"><span class="t">{label}</span><span class="n">{_n(n)}<i>{_pct(n, total)}</i></span>'
        f'<span class="track" aria-hidden="true"><span class="fill" style="width:{max(1.5, 100 * n / top):.1f}%"></span></span></div>'
        for label, n in pairs) + "</div>")


def _trend_cols(trend):
    """Column chart in plain HTML and CSS (no chart script); the table below carries the same numbers."""
    pts = trend[-TREND_WEEKS:]
    if not pts:
        return ""
    peak = max(p["count"] for p in pts) or 1
    label = "New server identities per week: " + "; ".join(f'week of {p["week_start"]}: {p["count"]:,}{" (week in progress)" if p["partial"] else ""}' for p in pts)
    cols = []
    for p in pts:
        d = datetime.date.fromisoformat(p["week_start"])
        cols.append(f'<div class="sr-col{" part" if p["partial"] else ""}"><span class="v">{p["count"]:,}</span>'
                    f'<span class="bar" style="height:{max(1.0, 100 * p["count"] / peak):.1f}%"></span><span class="l">{d.strftime("%b")} {d.day}</span></div>')
    return f'<div class="sr-cols" role="img" aria-label="{esc(label)}">{"".join(cols)}</div>'


def _rows_table(head, rows):
    return ('<div class="sr-table"><table class="stats"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>")


def _citation(r):
    return (f"Kymata Labs. \u201cState of the MCP registry, {_week_label(r)}.\u201d getmcpindex, snapshot {r['snapshot_date']}. "
            f"{SITE}{BASE}{r['week']}/")


def _body(r, reports, latest):
    listed = r["listed"]
    ni = r["new_identities"]
    remote = r["transports"].get("Remote (hosted)", 0)
    top_cat = next(((c, n) for c, n in r["top_categories"] if c != "Other"), None)
    permalink = f"{BASE}{r['week']}/"
    lede = (f"As of the {esc(shell.human_day(r['snapshot_date']))} snapshot, the official MCP registry holds {_n(r['registry_records'])} latest-version server records. "
            f"{_n(listed)} are active and were updated in the last 30 days. getmcpindex first saw {_n(ni['this_week'])} new server identities this week so far"
            + (f" (after {_n(ni['prior_week'])} the week before)" if isinstance(ni.get("prior_week"), int) else "") + ". "
            f"{_pct(remote, listed)} of recently updated servers are remote (hosted)"
            + (f", and {esc(top_cat[0])} is the largest category with {_n(top_cat[1])} servers." if top_cat else "."))
    week_state = "in progress; this page updates with each daily build until the week ends" if latest or r is reports[max(reports)] else "complete; these figures are frozen"
    tiles = ('<div class="grid g4 m2 sr-tiles">'
             f'<div class="card stat"><div class="v">{_n(r["registry_records"])}</div><div class="k">Registry records</div></div>'
             f'<div class="card stat"><div class="v">{_n(listed)}</div><div class="k">Active, updated in 30 days</div></div>'
             f'<div class="card stat"><div class="v">{_n(ni["this_week"])}</div><div class="k">New identities this week</div></div>'
             f'<div class="card stat"><div class="v">{_pct(remote, listed)}</div><div class="k">Remote (hosted)</div></div></div>')
    trend = r.get("weekly_new_identities") or []
    trend_rows = [[f'<time datetime="{esc(p["week_start"])}">{esc(p["week_start"])}</time>', _n(p["count"]) + (" (in progress)" if p["partial"] else "")] for p in reversed(trend[-TREND_WEEKS:])]
    cats = [(f'<a href="/category/{hubs.category_slug(c)}/">{esc(c)}</a>' if c != "Other" else esc(c), n) for c, n in r["top_categories"][:TOP_N]]
    pk = [(esc(k), n) for k, n in r["package_types"]]
    trp = [(esc(k), n) for k, n in r["transports"].items()]
    dl = [[str(i), f'<a href="/s/{esc(x["slug"])}">{esc(x["title"])}</a><span class="sr-sub">{esc(x["npm_package"])}</span>', _n(x["weekly_downloads"])]
          for i, x in enumerate(r["most_downloaded"], 1)]
    gr = [[str(i), f'<a href="/s/{esc(x["slug"])}">{esc(x["title"])}</a><span class="sr-sub">{esc(x["npm_package"])}</span>', _n(x["prior_week"]), _n(x["last_week"]), f'+{x["growth_pct"]:g}%']
          for i, x in enumerate(r["fastest_growing"], 1)]
    npm_end = r.get("npm_week_ending")
    npm_note = f"npm downloads for the week ending {esc(npm_end)}" if npm_end else "npm downloads for the last complete week"
    history = [[f'<a href="{BASE}{esc(k)}/">{esc(_week_label(v).capitalize())}</a>', _n(v.get("registry_records")), _n(v.get("listed")),
                _n((v.get("new_identities") or {}).get("this_week"))] for k, v in sorted(reports.items(), reverse=True)]
    cite = _citation(r)
    cite_block = (f'<section class="d-card" id="cite"><h2 class="d-h">How to cite</h2>'
                  f'<p>Link to the permalink for this week, <a href="{permalink}">{SITE}{permalink}</a>, so the figures you quote stay the same. Suggested citation:</p>'
                  f'<pre class="code" data-copy="{esc(cite)}"><code tabindex="0">{esc(cite)}</code><button class="copy" type="button" aria-label="Copy citation">{shell.ICON_COPY}<span>Copy</span></button></pre>'
                  '<p class="sr-dl">Download every week: <a href="/state-of-mcp/state-of-mcp.json">JSON</a> · <a href="/state-of-mcp/state-of-mcp.csv">CSV</a>. '
                  'Free to reuse with a link to this page; see <a href="/terms/#reuse">reuse terms</a>.</p></section>')
    method = ('<section class="d-card" id="method"><h2 class="d-h">Method and limits</h2><ul>'
              f'<li>Source: a complete cursor traversal of the official MCP registry API (latest versions), finished <time datetime="{esc(r["snapshot"])}">{esc(shell.human_at(r["snapshot"]))}</time>.</li>'
              '<li>“Active, updated in 30 days” is every record the registry marks active whose latest version changed in the last 30 days. Deleted, deprecated and quieter records are counted separately.</li>'
              f'<li>“New server identities” counts registry names getmcpindex saw for the first time in a complete capture during the week (Monday to Sunday, UTC). The series starts the week of {esc(TREND_START)}; earlier dates were bulk imports.</li>'
              f'<li>{_n(r["versions_published_last_7_days"])} servers published a new latest version in the 7 days before the snapshot; that counts releases, not new servers.</li>'
              f'<li>Downloads are {npm_note}, counting each npm package once. Growth compares the last two complete weeks and needs at least {_n(r["fastest_growing_min_prior_week"])} downloads in the earlier week.</li>'
              '<li>Categories are keyword-inferred from names and descriptions. Transports and packages are publisher declarations, not tested availability, safety or quality.</li></ul></section>')
    archive = ""
    if latest:
        archive = (f'<section class="d-card" id="archive"><h2 class="d-h">Every weekly report</h2>'
                   + _rows_table(["Week", "Registry records", "Active, 30 days", "New identities"], history) + "</section>")
    return (f'<h1>State of the MCP registry</h1>'
            f'<p class="d-desc"><strong>{esc(_week_label(r).capitalize())} ({esc(_range(r))}). {lede}</strong></p>'
            f'<p class="run-note">This week is {week_state}. Permalink: <a href="{permalink}">{SITE}{permalink}</a></p>'
            + tiles
            + '<div class="sr-grid">'
            + f'<section class="d-card sr-wide" id="growth"><h2 class="d-h">New server identities per week</h2><p>First seen by getmcpindex in a complete registry capture. The lighter bar is the week in progress.</p>{_trend_cols(trend)}'
            + _rows_table(["Week of", "New identities"], trend_rows) + '</section>'
            + f'<section class="d-card" id="categories"><h2 class="d-h">Top categories</h2><p>Share of the {_n(listed)} active servers.</p>{_bars(cats, listed)}</section>'
            + f'<section class="d-card" id="transport"><h2 class="d-h">How servers connect</h2><p>Declared transport, active servers.</p>{_bars(trp, listed)}'
            + f'<h3 class="sr-h3" id="packages">Package types</h3><p>Declared package registries. A server can declare more than one.</p>{_bars(pk, listed)}</section>'
            + f'<section class="d-card sr-wide" id="downloads"><h2 class="d-h">Most downloaded</h2><p>{npm_note.capitalize()}.</p>'
            + (_rows_table(["#", "Server", "Downloads"], dl) if dl else "<p>No npm download data in this snapshot.</p>") + '</section>'
            + f'<section class="d-card sr-wide" id="growing"><h2 class="d-h">Fastest growing</h2><p>Week-over-week npm downloads, at least {_n(r["fastest_growing_min_prior_week"])} in the earlier week.</p>'
            + (_rows_table(["#", "Server", "Prior week", "Last week", "Growth"], gr) if gr else "<p>No server cleared the growth threshold this week.</p>") + '</section>'
            + '</div>' + cite_block + method + archive)


def _dataset(r, url):
    return {"@context": "https://schema.org", "@type": "Dataset", "name": f"State of the MCP registry, {_week_label(r)}",
            "description": clamp(f"Weekly counts from the official MCP registry: {r['registry_records']:,} records, {r['listed']:,} active servers updated in 30 days, new server identities per week, categories, transports, package types and npm downloads.", 120, 300),
            "url": url, "temporalCoverage": f"{r['week_start']}/{r['week_end']}", "dateModified": r["snapshot"],
            "creator": {"@type": "Organization", "name": "Kymata Labs", "url": "https://kymatalabs.com/"},
            "publisher": {"@type": "Organization", "name": "getmcpindex", "url": SITE + "/"},
            "isBasedOn": "https://registry.modelcontextprotocol.io/", "isAccessibleForFree": True, "license": SITE + "/terms/#reuse",
            "keywords": ["MCP", "Model Context Protocol", "MCP registry", "MCP servers", "statistics"],
            "variableMeasured": ["registry records", "active servers updated in 30 days", "new server identities per week", "servers by category",
                                 "servers by transport", "servers by package type", "weekly npm downloads"],
            "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + BASE + "state-of-mcp.json"},
                             {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + BASE + "state-of-mcp.csv"}]}


def _csv(reports):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["week", "snapshot", "metric", "key", "value"])
    for k in sorted(reports):
        r = reports[k]
        snap = r.get("snapshot", "")
        for m in ("registry_records", "listed", "outside_window", "deprecated", "deleted", "versions_published_last_7_days"):
            if m in r:
                w.writerow([k, snap, m, "", r[m]])
        ni = r.get("new_identities") or {}
        if "this_week" in ni:
            w.writerow([k, snap, "new_identities_this_week", "", ni["this_week"]])
        for p in r.get("weekly_new_identities") or []:
            w.writerow([k, snap, "new_identities_by_week", p["week"], p["count"]])
        for name, n in (r.get("transports") or {}).items():
            w.writerow([k, snap, "transport", name, n])
        for name, n in r.get("package_types") or []:
            w.writerow([k, snap, "package_type", name, n])
        for name, n in r.get("top_categories") or []:
            w.writerow([k, snap, "category", name, n])
        for x in r.get("most_downloaded") or []:
            w.writerow([k, snap, "most_downloaded", x["slug"], x["weekly_downloads"]])
        for x in r.get("fastest_growing") or []:
            w.writerow([k, snap, "fastest_growing_pct", x["slug"], x["growth_pct"]])
    return buf.getvalue()


def write(static, data, reports):
    """Write /state-of-mcp/ (latest), one permalink per stored week and the JSON/CSV downloads. Returns sitemap rows."""
    shell.bind(data)
    static = pathlib.Path(static)
    root = static / "state-of-mcp"
    root.mkdir(parents=True, exist_ok=True)
    latest_key = max(reports)
    urls = []
    for key, r in sorted(reports.items()):
        if not isinstance(r.get("transports"), dict):
            continue  # an incomplete stored week keeps its JSON/CSV rows but gets no page
        url = f"{SITE}{BASE}{key}/"
        title = f"State of the MCP Registry, {_week_label(r).capitalize()} ({_range(r)})" + shell.SUFFIX
        desc = clamp(f"MCP registry statistics for {_week_label(r)}: {r['registry_records']:,} records, {r['listed']:,} active servers, new servers per week, top categories, transports and npm downloads.")
        crumbs = [("Home", SITE + "/"), ("State of the MCP registry", SITE + BASE), (_week_label(r).capitalize(), url)]
        dest = root / key / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page(title, desc, url, crumbs, _body(r, reports, False), [_dataset(r, url)]))
        urls.append((url, r.get("snapshot_date") or r["week_end"]))
    r = reports[latest_key]
    url = SITE + BASE
    title = f"State of the MCP Registry: Weekly Report ({_range(r)})" + shell.SUFFIX
    desc = clamp(f"Weekly MCP registry report: {r['registry_records']:,} server records, {r['listed']:,} active, {r['new_identities']['this_week']:,} new this week, categories, transports and most downloaded servers.")
    (root / "index.html").write_text(page(title, desc, url, [("Home", SITE + "/"), ("State of the MCP registry", url)], _body(r, reports, True), [_dataset(r, url)]))
    urls.insert(0, (url, r["snapshot_date"]))
    (root / "state-of-mcp.json").write_text(json.dumps({"schema_version": 1, "title": "State of the MCP registry", "publisher": "getmcpindex (Kymata Labs)",
                                                        "url": SITE + BASE, "license": SITE + "/terms/#reuse", "latest": latest_key, "weeks": reports}, indent=1, ensure_ascii=False))
    (root / "state-of-mcp.csv").write_text(_csv(reports))
    return urls
