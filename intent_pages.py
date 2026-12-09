"""High-intent pages: /best-mcp-servers/ and one hub per AI app.

Counts and install lines come from the snapshot. A server with no weekly npm
count is left out of the ranking rather than given a made-up score.
"""
import pathlib

import shell
from build_data import auth_label, client_setup, display_name, install_command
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


GUIDE_SLUGS = {"gemini": "gemini-cli"}


def guide_slug(app_slug):
    """The /guides/add-mcp-server-to-<slug>/ page for an app hub (Gemini's guide covers the Gemini CLI)."""
    return GUIDE_SLUGS.get(app_slug, app_slug)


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
        kind = {"Local": "Local · stdio", "Remote": "Remote · HTTP"}.get(x.get("transport") or "", x.get("transport") or "Listed")
        badges = f'<span class="badge{" b-ok" if x.get("transport")=="Remote" else ""}">{esc(kind)}</span>'
        if x.get("auth_badge"):
            badges += ('<span class="badge b-warn"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l3 3"/></svg>'
                       + esc(x["auth_badge"]) + "</span>")
        elif x.get("no_auth") or auth_label(x, setup) == "No auth":
            badges += f'<span class="badge b-ok">{shell.ICON_LOCK}No auth</span>'
        elif auth_label(x, setup) not in ("Not declared", "No auth"):
            badges += f'<span class="badge b-warn">{esc(auth_label(x, setup))}</span>'
        cmd = install_command(x) or code
        install = (f'<button class="cbtn copy" type="button" data-copy="{esc(cmd)}" aria-label="Copy install for {esc(display_name(x.get("title"), x["name"]))}">{shell.ICON_COPY}Install</button>'
                   if cmd else f'<span class="cbtn cbtn-slot" aria-hidden="true">{shell.ICON_COPY}Install</span>')
        body.append(
            f'<div class="rank"><span class="no{" top" if i <= 3 else ""}">{i:02d}</span><div style="min-width:0"><div class="chips" style="align-items:center"><a class="rk-name" href="/s/{esc(x["slug"])}"><b>{esc(display_name(x.get("title"), x["name"]))}</b></a>{badges}</div>'
            f'<p class="d">{esc(x.get("description") or "")}</p>'
            f'<div class="bar" aria-hidden="true"><i style="width:{width}%"></i></div></div>'
            f'<div class="hide-m mono dim" style="font-size:12px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{esc(x.get("name") or "")}</div>'
            f'<div class="r"><span><span class="big">{x["npm_weekly"]:,}</span> <span class="dim" style="font-size:13px">/wk</span></span>{install}</div></div>')
    return '<div class="sec" style="padding-top:20px"><div class="list">' + "".join(body) + "</div></div>"


def _stack(rows):
    cards = []
    for x in rows[:3]:
        cards.append(
            f'<a class="card" href="/s/{esc(x["slug"])}"><b>{esc(display_name(x.get("title"), x["name"]))}</b>'
            f'<span>{esc(x.get("category") or "Uncategorized")} · {x["npm_weekly"]:,} npm / week</span></a>')
    if not cards:
        cards.append("<p>No weekly install counts in this snapshot yet. Search the registry instead of guessing a stack.</p>")
    return ('<section class="aimod" id="stack"><h2 class="d-h">Build my MCP stack</h2>'
            '<p class="run-note">Describe what you are building to get suggestions. Until then, these are the three servers with the most weekly npm installs. Every pick comes from this snapshot. Nothing is invented.</p>'
            '<form class="stack-form"><label for="stack-q">What are you building?</label>'
            '<input id="stack-q" name="prompt" maxlength="500" autocomplete="off" placeholder="Next.js app with Postgres">'
            '<button class="btn-line" type="submit">Build stack</button></form>'
            '<div class="stack-out">' + "".join(cards) + "</div></section>")


def _write(static, rel, title, desc, h1, body, crumb, extra, html_h1=False, mid=None, raw=False):
    url = f"{SITE}/{rel}"
    dest = pathlib.Path(static) / rel / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    crumbs = [("Home", SITE + "/")] + ([mid] if mid else []) + [(crumb, url)]
    shown = "" if raw else f"<h1>{h1 if html_h1 else esc(h1)}</h1>"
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
    listed_n = data["server_count"] if isinstance(data.get("server_count"), int) else len(rows)
    fetched = next((x.get("npm_fetched") for x in ranked if x.get("npm_fetched")), day)
    best_body = (
        f'<div class="fold"><div style="margin-top:20px;max-width:860px"><span class="kicker">Updated weekly · npm installs, 7 days to {esc(shell.human_short(fetched))}</span>'
        '<h1>The best MCP servers, <em>ranked by real installs</em></h1>'
        f'<p class="lead" style="margin-top:14px">Top 10 of {listed_n:,} by weekly npm downloads. Remote-only servers have no npm count, so they appear in their own list below.</p></div>'
        '<div class="scrollx" tabindex="0" aria-label="Install lines by AI app" style="margin-top:24px">'
        + "".join(f'<a class="pill ai" href="/{slug}/">{esc(n)}</a>' for n, slug in (("Claude Code", "claude-code"), ("Cursor", "cursor"), ("Codex", "codex"), ("ChatGPT", "chatgpt"), ("Gemini", "gemini")))
        + '</div>'
        + _rank_table(ranked)
        + '<p class="run-note rank-note">Counts are npm downloads per week. Install lines for each AI app are on each server page.</p>'
        + _stack(ranked)
        + '<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
        + "".join(f"<h3 class=\"faq-q\">{esc(q)}</h3><p>{esc(a)}</p>" for q, a in best_faq) + "</section></div>"
    )
    urls.append((_write(static, "best-mcp-servers/", best_title, best_desc,
                        "", best_body, "Best MCP servers", _faq(best_faq), raw=True), day))
    for slug, name, _hint, labels, how in APPS:
        guide = f"/guides/add-mcp-server-to-{guide_slug(slug)}/"
        shown = []
        for x in ranked:
            setup = client_setup(x) or {}
            blocks = dict(setup.get("blocks") or [])
            code = x.get("claude_code") if slug == "claude-code" and x.get("claude_code") else next((blocks[lab] for lab in labels if lab in blocks), None)
            if code and slug == "chatgpt":
                code = "\n".join(l for l in str(code).split("\n") if not l.startswith("Settings →")).strip()  # the menu path is said once, in the hero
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
        template_lines = {
            "claude-code": ("claude mcp add --transport http NAME URL", "claude mcp add --transport stdio NAME -- npx -y PACKAGE"),
            "cursor": ('{\n  "mcpServers": {\n    "NAME": {\n      "command": "npx",\n      "args": ["-y", "PACKAGE"]\n    }\n  }\n}',),
            "codex": ("codex mcp add NAME -- npx -y PACKAGE",),
            "chatgpt": ("Settings → MCP servers → Add server",),
            "gemini": ("gemini mcp add --transport http NAME URL",),
        }.get(slug, ())
        def words(cmd):
            return shell.code_words(cmd)
        def copy_btn():
            return f'<button class="copy" type="button" aria-label="Copy">{shell.ICON_COPY}<span class="hide-m">Copy</span></button>'
        def code_block(cmd):
            cmd = str(cmd)
            if "\n" in cmd or cmd[:1] in "{[" or "→" in cmd:
                # a config file or UI path, not a shell line: no prompt, keep its own line breaks
                return f'<pre class="code" data-copy="{esc(cmd)}"><code tabindex="0">{esc(cmd)}</code>{copy_btn()}</pre>'
            return (f'<div class="code" data-copy="{esc(cmd)}"><span class="pr">$</span><span class="tx" tabindex="0">{words(cmd)}</span>'
                    f'{copy_btn()}</div>')
        templates = "".join(
            f'<div style="margin-top:{"12" if i == 0 else "8"}px">{code_block(line)}</div>'
            for i, line in enumerate(template_lines))
        def example_card(x, code):
            remote = x.get("transport") == "Remote"
            kind = "Remote · HTTP" if remote else "Local · stdio"
            badge = f'<span class="badge{" b-ok" if remote else ""}">{esc(kind)}</span>'
            if x.get("no_auth"):
                badge += f'<span class="badge b-ok">{shell.ICON_LOCK}No auth</span>'
            title = esc(display_name(x.get("title"), x["name"]))
            return (f'<div class="card" style="min-width:0"><div class="chips" style="align-items:center;justify-content:space-between">'
                    f'<span class="chips" style="align-items:center"><b style="font-size:16px">{title}</b>{badge}</span>'
                    f'<span class="n muted" style="font-size:14px;margin-left:auto">{x["npm_weekly"]:,}/wk</span></div>'
                    f'<div style="margin-top:12px">{code_block(code)}</div></div>')
        examples = (f'<div class="sec" style="padding-top:40px"><div class="sec-h"><div><h2>Most installed with a {esc(name)} line</h2></div></div><div class="stack">'
                    + "".join(example_card(x, code) for x, code in shown) + "</div></div>") if shown else "<p>No server in this snapshot has both a weekly npm count and a ready command for this app.</p>"
        line_title = "Add any server in one line" if slug in ("claude-code", "codex", "gemini") else f"Add any server in {esc(name)}"
        line_card = f'<div class="card"><b>{line_title}</b>{templates}</div>' if templates else ""
        lead = ("Every server here has a ready claude mcp add line. Copy, paste, then check with /mcp."
                if slug == "claude-code" else how)
        body = (f'<div class="fold"><div style="margin-top:20px;max-width:860px"><span class="kicker">AI app hub</span>'
                f'<h1>MCP servers for {esc(name)}</h1>'
                f'<p class="lead" style="margin-top:14px">{esc(lead)}</p></div>'
                + (f'<div class="card" style="margin-top:24px;border-color:var(--accline)"><b>{line_title}</b>{templates}'
                   f'<a class="link" href="{guide}" style="margin-top:12px;display:inline-flex">Full setup guide →</a></div>' if templates else "")
                + examples
                + '<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
                + "".join(f"<h3 class=\"faq-q\">{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq) + "</section></div>")
        urls.append((_write(static, f"{slug}/", title, desc, f"MCP servers for {name}", body, name, _faq(faq), mid=("AI apps", SITE + "/guides/"), raw=True), day))
    return urls
