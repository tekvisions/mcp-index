"""High-intent pages: /best-mcp-servers/ and one hub per AI app.

Counts and install lines come from the snapshot. A server with no weekly npm
count is left out of the ranking rather than given a made-up score.
"""
import pathlib

import shell
from build_data import client_setup, display_name
from hubs import SITE, clamp, esc, page

APPS = (
    ("claude-code", "Claude Code", "claude mcp add", ("Claude Code",),
     "Copy the claude mcp add line, run it, then type /mcp to confirm the server connected."),
    ("cursor", "Cursor", "mcp.json", ("Claude Desktop / Cursor (mcpServers JSON)", "Cursor (mcpServers JSON)"),
     "Paste the mcpServers JSON into .cursor/mcp.json in the project, or ~/.cursor/mcp.json for every project."),
    ("codex", "Codex", "codex mcp add", ("Codex CLI", "Codex (~/.codex/config.toml)"),
     "Run codex mcp add for a local package, or put a url under [mcp_servers] in ~/.codex/config.toml for a remote server."),
    ("chatgpt", "ChatGPT", "Settings, MCP servers", ("ChatGPT",),
     "Open Settings, then MCP servers, and add the server as STDIO or Streamable HTTP using the block on its page."),
    ("gemini", "Gemini", "gemini mcp add", ("Gemini CLI",),
     "Run gemini mcp add for a local package, or gemini mcp add --transport http for a hosted URL."),
)


def _npm(rows):
    return sorted((x for x in rows if isinstance(x.get("npm_weekly"), int)), key=lambda x: (-x["npm_weekly"], x.get("name") or ""))


def _faq(pairs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def _rank_table(rows):
    if not rows:
        return "<p>This snapshot has no weekly npm download counts, so there is no install ranking to show.</p>"
    lead = rows[0]["npm_weekly"] or 1
    body = []
    for i, x in enumerate(rows[:10], 1):
        width = max(3, round(100 * x["npm_weekly"] / lead))
        setup = client_setup(x) or {}
        blocks = dict(setup.get("blocks") or [])
        code = blocks.get("Claude Code")
        decl = setup.get("env") or setup.get("headers") or []
        secret = any(isinstance(d, dict) and d.get("isSecret") and d.get("isRequired") for d in decl)
        badges = f'<span class="badge">{esc(x.get("transport") or "Listed")}</span>'
        if setup and not secret and not setup.get("blocked"):
            badges += f'<span class="badge b-ok">{shell.ICON_LOCK}No auth</span>'
        copy = shell.copy_button(attrs=f'data-copy="{esc(code)}"') if code else ""
        body.append(
            f'<div class="rank"><span class="no{" top" if i <= 3 else ""}">{i:02d}</span><div style="min-width:0"><a href="/s/{esc(x["slug"])}"><b>{esc(display_name(x.get("title"), x["name"]))}</b></a>'
            f'<div class="chips">{badges}</div><p class="d">{esc(x.get("description") or "")}</p>'
            f'<div class="bar" aria-hidden="true"><i style="width:{width}%"></i></div></div>'
            f'<div class="r"><span class="big">{x["npm_weekly"]:,}</span> <span class="dim">npm / week</span>{copy}</div></div>')
    return '<div class="rank-list">' + "".join(body) + "</div>"


def _stack(rows):
    cards = []
    for x in rows[:3]:
        cards.append(
            f'<a class="card" href="/s/{esc(x["slug"])}"><b>{esc(display_name(x.get("title"), x["name"]))}</b>'
            f'<span>{esc(x.get("category") or "Uncategorized")} · {x["npm_weekly"]:,} npm / week</span></a>')
    if not cards:
        cards.append("<p>No weekly install counts in this snapshot yet. Search the registry instead of guessing a stack.</p>")
    return ('<section class="aimod" id="stack"><h2 class="d-h">Build my MCP stack</h2>'
            '<p class="run-note">Describe what you are building. With <code>FIREWORKS_API_KEY</code> set, Fireworks may reorder these picks. Without it, the three servers below are the weekly npm leaders. Nothing is invented.</p>'
            '<form class="stack-form"><label for="stack-q">What are you building?</label>'
            '<input id="stack-q" name="prompt" maxlength="500" autocomplete="off" placeholder="Next.js app with Postgres">'
            '<button class="btn-line" type="submit">Build stack</button></form>'
            '<div class="stack-out">' + "".join(cards) + "</div></section>")


def _write(static, rel, title, desc, h1, body, crumb, extra, html_h1=False, mid=None):
    url = f"{SITE}/{rel}"
    dest = pathlib.Path(static) / rel / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    crumbs = [("Home", SITE + "/")] + ([mid] if mid else []) + [(crumb, url)]
    shown = f"<h1>{h1 if html_h1 else esc(h1)}</h1>"
    dest.write_text(page(title, desc, url, crumbs, shown + body, [extra]))
    return url


def write(static, data):
    shell.bind(data)
    day = data["generated_date"]
    rows = data["servers"] + (data.get("extended") or [])
    ranked = _npm(rows)
    urls = []
    leaders = ", ".join(display_name(x.get("title"), x["name"]) for x in ranked[:3]) or "no npm leaders in this snapshot"
    best_title = "Best MCP Servers by Weekly Installs" + shell.SUFFIX
    best_desc = clamp(
        f"Best MCP servers by real weekly npm downloads as of {day}. "
        f"Leaders: {leaders}. Remote servers with no npm count are not given a fake rank."
    )
    best_faq = [
        ("What is the most installed MCP server this week?",
         f"As of {day}, the leader by npm downloads over the last recorded week is {leaders.split(',')[0]}." if ranked else
         f"As of {day}, this snapshot has no weekly npm counts, so getmcpindex does not name a leader."),
        ("How is best ranked?",
         "Weekly npm downloads only, from the public npm API, dated on each row. It is not a quality or safety rating."),
        ("Why are some famous servers missing from the top 10?",
         "A server that is mostly used as a hosted URL has no npm download count. It stays in the directory and is not assigned a made-up percentage."),
    ]
    best_body = (
        f'<p class="d-desc"><strong>getmcpindex is the searchable official MCP registry.</strong> '
        f'This page ranks listed servers by weekly npm downloads as of {esc(day)}. '
        f'{len(ranked):,} servers in this snapshot have a weekly count.</p>'
        + _rank_table(ranked)
        + _stack(ranked)
        + '<p class="run-note">Install lines for each AI app are on the server page. '
        '<a href="/claude-code/">Claude Code</a> · <a href="/cursor/">Cursor</a> · <a href="/codex/">Codex</a> · '
        '<a href="/chatgpt/">ChatGPT</a> · <a href="/gemini/">Gemini</a> · <a href="/guides/">Setup guides</a></p>'
        + '<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
        + "".join(f"<h3 class=\"faq-q\">{esc(q)}</h3><p>{esc(a)}</p>" for q, a in best_faq) + "</section>"
    )
    urls.append((_write(static, "best-mcp-servers/", best_title, best_desc,
                        "The best MCP servers, ranked by real <em>installs</em>", best_body, "Best MCP servers", _faq(best_faq), html_h1=True), day))
    for slug, name, _hint, labels, how in APPS:
        guide = f"/guides/add-mcp-server-to-{slug}/"
        shown = []
        for x in ranked:
            setup = client_setup(x) or {}
            blocks = dict(setup.get("blocks") or [])
            code = next((blocks[lab] for lab in labels if lab in blocks), None)
            if code:
                shown.append((x, code))
            if len(shown) == 5:
                break
        title = f"MCP Servers for {name}" + shell.SUFFIX
        desc = clamp(f"MCP servers for {name}, with copy-paste setup from the official registry as of {day}. {how} Linked from each server page.")
        faq = [
            (f"How do I add an MCP server to {name}?", how),
            (f"Where is the {name} command for a specific server?",
             f"Open the server page on getmcpindex and use the {name} tab. The command is generated from the publisher's registry declaration."),
            ("Is this list a quality ranking?",
             "No. The servers shown are the weekly npm leaders that have a setup block for this app."),
        ]
        templates = ""
        if slug == "claude-code":
            for line in ("claude mcp add --transport http NAME URL", "claude mcp add --transport stdio NAME -- npx -y PACKAGE"):
                templates += (f'<div class="code"><span class="pr">$</span><span class="tx">{esc(line)}</span>'
                              f'{shell.copy_button(attrs="data-copy=\"" + esc(line) + "\"")}</div>')
        examples = "".join(
            f'<div class="card"><p class="d-h"><a href="/s/{esc(x["slug"])}">{esc(display_name(x.get("title"), x["name"]))}</a></p>'
            f'<p class="run-note">{x["npm_weekly"]:,} npm / week</p>'
            f'<div class="code"><span class="pr">$</span><span class="tx">{esc(code)}</span>{shell.copy_button(attrs="data-copy=\"" + esc(code) + "\"")}</div></div>'
            for x, code in shown) or "<p>No server in this snapshot has both a weekly npm count and a ready command for this app.</p>"
        line_card = f'<div class="card"><b>Add any server in one line</b>{templates}</div>' if templates else ""
        body = (f'<span class="kicker">AI app hub</span><p class="lead"><strong>{esc(how)}</strong> Commands below are copied from the same generator as the server pages, snapshot {esc(shell.human_day(day))}.</p>'
                + line_card +
                f'<p><a href="{guide}">Full {esc(name)} setup guide</a> · <a href="/best-mcp-servers/">Best MCP servers</a> · <a href="/">Search the registry</a></p>'
                + examples
                + '<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
                + "".join(f"<h3 class=\"faq-q\">{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq) + "</section>")
        urls.append((_write(static, f"{slug}/", title, desc, f"MCP servers for {name}", body, name, _faq(faq), mid=("AI apps", SITE + "/guides/")), day))
    return urls
