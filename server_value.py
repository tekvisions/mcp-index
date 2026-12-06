"""Per-server value module for indexable server pages: download trend, maintenance signals,
alternatives and a page-specific FAQ.

Every number comes from the snapshot (registry, GitHub, npm) and is shown with its date. Nothing
here runs or tests a server; the maintenance signals are published facts, combined by the rules
on /editorial-policy/#signals.
"""
import datetime, html


def _d(iso):
    """A date for people: Dec 2, 2026. Falls back to the text it was given."""
    import shell
    return shell.human_day(iso) if iso else ""

e = html.escape
TREND_PCT = 20  # change in mean weekly downloads (last 4 weeks vs first 4) that counts as rising/falling


def _usage(x):
    return ((x.get("npm_weekly") or 0), ((x.get("github") or {}).get("stars") or 0))


def _repo(x):
    r = x.get("repository")
    r = (r.get("url") if isinstance(r, dict) else r) or ""
    return r.lower().rstrip("/").removesuffix(".git")


def trend_direction(weeks):
    """'rising', 'falling', 'steady', 'new' (no downloads in the first 4 weeks) or None (no series)."""
    if not isinstance(weeks, list) or len(weeks) != 12 or not any(weeks):
        return None
    first, last = sum(weeks[:4]) / 4, sum(weeks[-4:]) / 4
    if first == 0:
        return "new"
    pct = 100 * (last - first) / first
    return "rising" if pct >= TREND_PCT else "falling" if pct <= -TREND_PCT else "steady"


def week_ends(through):
    end = datetime.date.fromisoformat(through)
    return [(end - datetime.timedelta(days=7 * (11 - i))).isoformat() for i in range(12)]


def trend_block(s, name):
    weeks, through = s.get("npm_weeks"), s.get("npm_through")
    if not weeks or not through or not any(weeks):
        return ""
    ends = week_ends(through)
    top = max(weeks)
    w, h, gap, base = 34, 96, 6, 104
    bars = []
    for i, n in enumerate(weeks):
        x = 4 + i * (w + gap)
        bh = max(2, round(h * n / top)) if n else 0
        y, r = base - bh, min(4, bh / 2) if bh else 0
        shape = (f'<path class="tb" d="M{x},{base}V{y + r}Q{x},{y} {x + r},{y}H{x + w - r}Q{x + w},{y} {x + w},{y + r}V{base}Z"/>' if bh
                 else f'<rect class="tz" x="{x}" y="{base - 1}" width="{w}" height="1"/>')
        bars.append(f'<g><title>Week to {ends[i]}: {n:,} downloads</title>{shape}'
                    f'<rect class="hit" x="{x - gap / 2}" y="0" width="{w + gap}" height="{base}"/></g>')
    d = trend_direction(weeks)
    first4, last4 = sum(weeks[:4]), sum(weeks[-4:])
    change = (f"{'up' if last4 >= first4 else 'down'} {abs(100 * (last4 - first4) / first4):.0f}% on the first four weeks"
              if first4 else "with no downloads recorded in the first four weeks")
    lede = (f"{weeks[-1]:,} downloads in the week to {through}; the last four weeks averaged {last4 / 4:,.0f} a week, {change} "
            f"({d}).")
    rows = "".join(f"<tr><td>{ends[i]}</td><td>{n:,}</td></tr>" for i, n in enumerate(weeks))
    return ('<section class="d-card trend" id="trend">'
            f'<h2 class="d-h">npm downloads, last 12 weeks</h2><p class="trend-lede">{e(lede)}</p>'
            f'<svg class="trend-svg" viewBox="0 0 480 {base + 4}" role="img" aria-label="Weekly npm downloads of {e(name)} for the 12 weeks to {through}">'
            f'<line class="tbase" x1="0" y1="{base}" x2="480" y2="{base}"/>{"".join(bars)}</svg>'
            f'<div class="trend-axis"><span>{ends[0]}</span><span>{through}</span></div>'
            f'<details class="trend-data"><summary>Weekly numbers</summary><table><thead><tr><th scope="col">Week ending</th>'
            f'<th scope="col">Downloads</th></tr></thead><tbody>{rows}</tbody></table></details>'
            f'<p class="run-note">Source: npm public download counts for {e((s.get("pkg_ids") or {}).get("npm") or "the package")}, summed into seven-day weeks ending {through}. '
            'Counts include automated installs such as CI.</p></section>')


def maintenance(s, day):
    """[(label, value, state)] with state in ok / warn / none. Facts only; see /editorial-policy/#signals."""
    out = []
    upd, days = (s.get("updated_at") or "")[:10], s.get("updated_days")
    if upd:
        age = f" ({int(days)} days before the {day} snapshot)" if isinstance(days, (int, float)) else ""
        out.append(("Registry entry updated", _d(upd) + age, "ok" if isinstance(days, (int, float)) and days <= 120 else "warn"))
    gh = s.get("github") if isinstance(s.get("github"), dict) else None
    if gh:
        if gh.get("archived"):
            out.append(("Source repository", "Archived by its owner (read-only)", "warn"))
        elif gh.get("pushed_at"):
            pushed = str(gh["pushed_at"])[:10]
            try:
                stale = (datetime.date.fromisoformat(day) - datetime.date.fromisoformat(pushed)).days > 180
            except ValueError:
                stale = False
            out.append(("Last commit pushed", f"{_d(pushed)} (GitHub, read {_d(gh.get('fetched') or day)})", "warn" if stale else "ok"))
        if "license" in gh:  # absent means never fetched; None means GitHub found no license
            out.append(("License", gh.get("license") or "None detected by GitHub", "ok" if gh.get("license") else "warn"))
    elif s.get("repository"):
        out.append(("Source repository", "Linked, not on GitHub, so no commit or license data", "none"))
    else:
        out.append(("Source repository", "None declared in the registry", "warn"))
    runs = []
    if s.get("pkg_ids"):
        runs.append("package " + ", ".join(f"{k} {v}" for k, v in sorted((s.get("pkg_ids") or {}).items())))
    if s.get("transport") == "Remote":
        runs.append("hosted endpoint")
    out.append(("Declared way to run", "; ".join(runs) if runs else "None declared", "ok" if runs else "warn"))
    d = trend_direction(s.get("npm_weeks"))
    if d:
        out.append(("npm downloads, 12 weeks", {"rising": "Rising", "falling": "Falling", "steady": "Steady", "new": "New in the last 12 weeks"}[d],
                    "warn" if d == "falling" else "ok"))
    return out


def maintenance_block(s, day):
    rows = "".join(f'<div class="ms ms-{st}"><dt>{e(k)}</dt><dd>{e(v)}</dd></div>' for k, v, st in maintenance(s, day))
    return ('<section class="d-card maint" id="maintenance"><h2 class="d-h">Maintenance signals</h2>'
            f'<dl class="ms-list">{rows}</dl><p class="run-note">Published facts, not a test of the server. '
            '<a href="/editorial-policy/#signals">How these signals are chosen</a>.</p></section>')


def alternatives(s, pool, n=5):
    """Same-category indexable servers, most used first, excluding the same package or repository."""
    mine = {_repo(s)} - {""}
    pkg = (s.get("pkg_ids") or {}).get("npm")
    out = []
    for x in pool:
        if x is s or x.get("name") == s.get("name") or (_repo(x) and _repo(x) in mine) or (pkg and (x.get("pkg_ids") or {}).get("npm") == pkg):
            continue
        out.append(x)
        if len(out) == n:
            break
    return out


def _reason(s, x):
    bits = []
    if isinstance(x.get("npm_weekly"), int):
        bits.append(f'{x["npm_weekly"]:,} npm downloads in the week to {_d(x.get("npm_fetched")) or "the snapshot"}')
    st = (x.get("github") or {}).get("stars")
    if isinstance(st, int):
        bits.append(f"{st:,} GitHub star{'s' if st != 1 else ''}")
    if x.get("transport") and x.get("transport") != s.get("transport"):
        bits.append(f'{x["transport"].lower()} instead of {(s.get("transport") or "unknown").lower()}')
    else:
        bits.append((x.get("transport") or "unknown").lower())
    return f'Also in {s.get("category") or "Other"}; ' + "; ".join(bits)


def alternatives_block(s, alts, cat_href):
    if not alts:
        return ""
    items = "".join(f'<li><a href="/s/{e(x["slug"])}">{e(x.get("title") or x["name"])}</a> <span class="ns">{e(x["name"])}</span>'
                    f'<span class="alt-why">{e(_reason(s, x))}</span></li>' for x in alts)
    return ('<section class="d-card alts" id="alternatives"><h2 class="d-h">Alternatives</h2>'
            f'<ol class="used">{items}</ol><p class="run-note">Other indexed servers in the same category, most used first. '
            f'<a href="{e(cat_href)}">See the whole category</a>.</p></section>')


def faq(s, display, summary, setup, alts):
    """[(question, answer)] answered from this page's facts only."""
    out = [(f"What is {display}?", summary + ((" " + s["description"].strip()) if (s.get("description") or "").strip() else ""))]
    cc = next((code for label, code in (setup or {}).get("blocks") or [] if label == "Claude Code"), None)
    if cc:
        out.append((f"How do I add {display} to Claude Code?",
                    f"Run: {cc} — the setup panel on this page has the equivalent for Claude Desktop, Cursor, Codex, Gemini CLI, OpenCode and ChatGPT. "
                    "It is generated from the publisher's registry entry and has not been run here."))
    elif (setup or {}).get("blocked"):
        out.append((f"How do I install {display}?", setup["blocked"]))
    t = s.get("transport")
    if t in ("Remote", "Local"):
        out.append((f"Is {display} a local or remote MCP server?",
                    "Remote: the publisher hosts it and your AI app connects over HTTP." if t == "Remote"
                    else "Local: it runs on your machine and your AI app talks to it over stdio."))
    upd = (s.get("updated_at") or "")[:10]
    gh = s.get("github") if isinstance(s.get("github"), dict) else {}
    if upd:
        a = f"Its registry entry was last updated on {upd}."
        if gh.get("archived"):
            a += " Its GitHub repository is archived (read-only)."
        elif gh.get("pushed_at"):
            a += f" Its GitHub repository was last pushed on {str(gh['pushed_at'])[:10]}."
        out.append((f"Is {display} still maintained?", a))
    use = []
    if isinstance(s.get("npm_weekly"), int):
        use.append(f'{s["npm_weekly"]:,} npm downloads in the week to {s.get("npm_fetched")}')
    if isinstance(gh.get("stars"), int):
        use.append(f'{gh["stars"]:,} GitHub stars on {gh.get("fetched")}')
    if use:
        out.append((f"How popular is {display}?", "It has " + " and ".join(use) + ". Popularity is not a quality or safety review."))
    if alts:
        out.append((f"What are alternatives to {display}?",
                    "Other indexed servers in the same category include " + ", ".join(x.get("title") or x["name"] for x in alts[:3]) + "."))
    return out


def faq_block(items):
    return ('<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
            + "".join(f'<h3 class="faq-q">{e(q)}</h3><p class="faq-a">{e(a)}</p>' for q, a in items) + "</section>")


def faq_ld(items):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}
