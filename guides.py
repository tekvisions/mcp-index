"""How-to guides and explainers that answer the questions people search for.

Every command and file format here was checked on CHECKED against the linked
official documentation. Examples are real servers from the snapshot, rendered by
the same build_data.client_setup() used on server pages, so a guide and a server
page can never disagree.
"""
import json, pathlib, re
from build_data import client_setup, display_name, text_auth_methods
import ads
import shell
from shell import SUFFIX
from hubs import SITE, esc, ld, clamp, page, row

CHECKED = "2026-12-01"


def _words(cmd):
    return shell.code_words(cmd)


def _cmd(cmd, prompt="$"):
    import shell
    return (f'<div class="code" data-copy="{esc(cmd)}"><span class="pr">{esc(prompt)}</span><span class="tx" tabindex="0">{_words(cmd)}</span>'
            f'<button class="copy" type="button" aria-label="Copy">{shell.ICON_COPY}<span class="hide-m">Copy</span></button></div>')


def _step(n, title, inner):
        return (f'<div class="step card" id="step-{n}"><span class="no top" style="width:44px;height:44px;border-radius:50%;background:var(--accbg);'
            f'border:1px solid var(--accline);display:grid;place-items:center;font:600 16px var(--mono);color:var(--acc)">{n}</span>'
            f'<div style="min-width:0"><p class="step-h">{esc(title)}</p>{inner}</div></div>')


def _guide_lead(c):
    return {
        "claude-code": "One command adds a server. Pick a scope, paste the line, then check it with /mcp.",
        "cursor": "One JSON file adds a server. Put it in the project or in your home directory.",
        "codex": "One command adds a local server. A URL in config.toml adds a remote one.",
        "chatgpt": "Add the server from Settings. Use the block on its page.",
        "gemini-cli": "One command adds a server. Use --transport http for a hosted URL.",
    }.get(c["slug"], f"Add a server to {c['name']} from its page on getmcpindex.")


def _guide_answer(c):
    if c["slug"] == "claude-code":
        return ('Run <span class="ic">claude mcp add --transport stdio NAME -- COMMAND</span> for a local server, or '
                '<span class="ic">claude mcp add --transport http NAME URL</span> for a remote one. Then type '
                '<span class="ic">/mcp</span> in Claude Code to confirm it\'s connected.')
    return " ".join(c["steps"])


def _guide_cards(c, examples):
    sample = "claude mcp add --transport http context7 https://mcp.context7.com/mcp"
    check, prompt = "/mcp", "›"
    add = None
    tip = 'Add <span class="ic">--scope project</span> to share it with your team in .mcp.json.' if c["slug"] == "claude-code" else ""
    if c["slug"] == "cursor":
        add = _code(".cursor/mcp.json", '{\n  "mcpServers": {\n    "context7": { "url": "https://mcp.context7.com/mcp" }\n  }\n}')
        check, prompt = "Cursor Settings → MCP", "›"
        tip = 'Use <span class="ic">~/.cursor/mcp.json</span> instead to have it in every project.'
    elif c["slug"] == "codex":
        sample, check, prompt = "codex mcp add context7 -- npx -y @upstash/context7-mcp", "codex mcp list", "$"
    elif c["slug"] == "chatgpt":
        add = _cmd("Settings → MCP servers → Add server", "›")
        check, prompt = "Restart ChatGPT", "›"
    elif c["slug"] == "gemini-cli":
        sample, check, prompt = "gemini mcp add --transport http context7 https://mcp.context7.com/mcp", "gemini mcp list", "$"
    tip = f'<p class="note" style="margin-top:10px">{tip}</p>' if tip else ""
    return "".join((
        _step(1, "Pick a server", '<p class="muted" style="margin-top:6px">Search the index or start with Context7 for live docs.</p>'),
        _step(2, "Add it", f'<div style="margin-top:12px">{add or _cmd(sample)}</div>{tip}'),
        _step(3, "Check it", f'<div style="margin-top:12px">{_cmd(check, prompt)}</div><p class="muted" style="margin-top:10px">You should see <b>context7 · connected</b>.</p>'),
        _step(4, "Fix common errors", '<ul class="prose" style="margin-top:8px;padding-left:20px"><li><b>spawn npx ENOENT</b>: install Node.js (the version the server&rsquo;s package requires) or use the full npx path.</li><li><b>401</b>: the server needs a key; add <span class="ic">--header</span>.</li></ul>'),
    ))
LOCAL_EXAMPLE = "io.github.microsoft/playwright-mcp"
REMOTE_EXAMPLE = "io.github.github/github-mcp-server"

CLIENTS = [
    {"slug": "claude-code", "name": "Claude Code", "doc": "https://code.claude.com/docs/en/mcp", "labels": ["Claude Code"],
     "steps": ["Copy the <code>claude mcp add</code> command for the server from its page on getmcpindex.",
               "Run it in your terminal. Use <code>--transport stdio</code> for a local package and <code>--transport http</code> for a hosted URL.",
               "Pass required secrets with <code>--env NAME=value</code> (local) or <code>--header \"Name: value\"</code> (remote)."]},
    {"slug": "claude-desktop", "name": "Claude Desktop", "doc": "https://modelcontextprotocol.io/docs/develop/connect-local-servers", "labels": ["Claude Desktop / Cursor (mcpServers JSON)"],
     "steps": ["Open <code>claude_desktop_config.json</code>: <code>~/Library/Application Support/Claude/</code> on macOS, <code>%APPDATA%\\Claude\\</code> on Windows, <code>~/.config/Claude/</code> on Linux.",
               "Add the server under <code>mcpServers</code> using the JSON from its page.",
               "Save, then completely quit and restart Claude Desktop so it starts the server."]},
    {"slug": "cursor", "name": "Cursor", "doc": "https://cursor.com/docs/context/mcp", "labels": ["Claude Desktop / Cursor (mcpServers JSON)", "Cursor (mcpServers JSON)"],
     "steps": ["Create <code>.cursor/mcp.json</code> in your project, or <code>~/.cursor/mcp.json</code> for every project.",
               "Add the server under <code>mcpServers</code>: <code>command</code>/<code>args</code>/<code>env</code> for a local package, <code>url</code>/<code>headers</code> for a hosted server.",
               "Save the file; the server appears in Cursor's MCP settings."]},
    {"slug": "codex", "name": "Codex", "doc": "https://developers.openai.com/codex/mcp", "labels": ["Codex CLI", "Codex (~/.codex/config.toml)"],
     "steps": ["For a local package run <code>codex mcp add &lt;name&gt; --env VAR=value -- &lt;command&gt;</code>.",
               "Or add an <code>[mcp_servers.&lt;name&gt;]</code> table to <code>~/.codex/config.toml</code> with <code>command</code>, <code>args</code> and <code>env</code>.",
               "For a hosted server set <code>url</code>; send secret headers with <code>env_http_headers</code> or <code>bearer_token_env_var</code>."]},
    {"slug": "gemini-cli", "name": "Gemini CLI", "doc": "https://geminicli.com/docs/tools/mcp-server/", "labels": ["Gemini CLI"],
     "steps": ["Run <code>gemini mcp add &lt;name&gt; &lt;command&gt; [args]</code> for a local package; add <code>-e KEY=value</code> for each secret.",
               "For a hosted server use <code>gemini mcp add --transport http &lt;name&gt; &lt;url&gt;</code>, with <code>--header</code> for each secret header.",
               "Check it with <code>gemini mcp list</code>."]},
    {"slug": "opencode", "name": "OpenCode", "doc": "https://opencode.ai/docs/mcp-servers/", "labels": ["OpenCode", "OpenCode (opencode.json)"],
     "steps": ["Run <code>opencode mcp add &lt;name&gt; --env KEY=value -- &lt;command&gt;</code> for a local package.",
               "Or add it under <code>mcp</code> in <code>opencode.json</code>: <code>\"type\": \"local\"</code> with a <code>command</code> array, or <code>\"type\": \"remote\"</code> with a <code>url</code>."]},
    {"slug": "chatgpt", "name": "ChatGPT", "doc": "https://learn.chatgpt.com/docs/extend/mcp", "labels": ["ChatGPT"],
     "steps": ["Open Settings → MCP servers → Add server.",
               "Enter a name and choose STDIO (with the server's command) or Streamable HTTP (with its URL).",
               "Save, then select Restart. Select Authenticate if the server asks you to sign in; type <code>/mcp</code> in the composer to see connected servers."]},
]


def _blocks(server, labels):
    setup = client_setup(server) or {}
    return [(lab, code) for lab, code in setup.get("blocks", []) if lab in labels]


def _code(label, code):
    import shell
    return (f'<div class="run-head"><span class="run-label">{esc(label)}</span></div>'
            f'<pre class="code" data-copy="{esc(code)}"><code tabindex="0">{shell.code_words(code)}</code><button class="copy" type="button" aria-label="Copy {esc(label)}">{shell.ICON_COPY}<span>Copy</span></button></pre>')


def _faq(pairs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def _flags(text):
    """Keep each --flag on one line: browsers may otherwise break after its hyphens."""
    return re.sub(r"(?<![\w-])(--[\w-]*)", r'<span class="flag">\1</span>', text)


def _write(static, rel, title, desc, h1, body, crumb, extra=(), html_h1=False, show_crumbs=True):
    url = f"{SITE}/{rel}"
    dest = pathlib.Path(static) / rel / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    crumbs = [("Home", SITE + "/"), ("Guides", SITE + "/guides/")] + ([(crumb, url)] if rel != "guides/" else [])
    shown = "" if h1 is None else f"<h1>{h1 if html_h1 else esc(h1)}</h1>"
    dest.write_text(page(title, desc, url, crumbs, shown + body, list(extra), show_crumbs=show_crumbs))
    return url


def write(static, data):
    """Write /guides/ and its pages; return [(url, lastmod)]."""
    import shell
    shell.bind(data)
    day = data["generated_date"]
    rows = {x["name"]: x for x in data["servers"] + (data.get("extended") or [])}
    local, remote = rows.get(LOCAL_EXAMPLE), rows.get(REMOTE_EXAMPLE)
    urls, index_links = [], []
    for c in CLIENTS:
        title = f"How to Add an MCP Server to {c['name']}" + SUFFIX
        if len(title) > 60:
            title = f"Add an MCP Server to {c['name']}" + SUFFIX
        desc = clamp(f"Step-by-step: add a local or remote MCP server to {c['name']}, with copy-paste commands checked against the official docs on {CHECKED}.")
        examples = ""
        for ex, kind in ((local, "local package"), (remote, "hosted (remote) server")):
            blocks = _blocks(ex, c["labels"]) if ex else []
            if blocks:
                examples += (f'<h3 class="d-h" style="margin-top:18px">Example: {esc(display_name(ex.get("title"), ex["name"]))} ({kind})</h3>'
                             + "".join(_code(l, cd) for l, cd in blocks)
                             + f'<p class="run-note">From the <a href="/s/{esc(ex["slug"])}#setup">{esc(display_name(ex.get("title"), ex["name"]))} server page</a>.</p>')
        answer = " ".join(c["steps"])
        steps = ('<ol class="howto">' + "".join(f'<li class="step"><span class="sn" aria-hidden="true">{i}</span><div><p>{_flags(s)}</p></div></li>'
                                                for i, s in enumerate(c["steps"], 1)) + "</ol>")
        pairs = [(f"How do I add an MCP server to {c['name']}?", " ".join(s.replace("<code>", "").replace("</code>", "").replace("&lt;", "<").replace("&gt;", ">") for s in c["steps"])),
                 (f"Where do I find the command for a specific server?", f"Each server page on getmcpindex shows a {c['name']} setup generated from the server's official registry declaration.")]
        faq = _faq(pairs)

        guide_steps = _guide_cards(c, examples)
        extra = ([("Where does Claude Code store MCP servers?", "Local scope lives in ~/.claude.json; project scope in .mcp.json at the repo root."),
                  ("How do I remove one?", "claude mcp remove NAME.")] if c["slug"] == "claude-code" else [])
        questions = ('<div class="sec" id="faq" style="padding-top:40px"><h2>Questions</h2><div class="faq" style="margin-top:16px">'
                     + "".join(f'<details{" open" if i == 0 else ""}><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for i, (q, a) in enumerate(pairs + extra))
                     + '</div></div>')
        pills = (("Claude Code", "claude-code"), ("Cursor", "cursor"), ("Codex", "codex"), ("ChatGPT", "chatgpt"), ("Gemini", "gemini-cli"), ("Windsurf", None))
        body = (f'<div class="fold"><div class="side"><div style="min-width:0">'
                f'<div class="crumbs"><a href="/">Home</a><i>/</i><a href="/guides/">Guides</a><i>/</i><span>{esc(c["name"])}</span></div>'
                f'<div style="margin-top:20px;max-width:860px">'
                f'<span class="kicker">Guide · 4 min · checked {shell.human_day(CHECKED)}</span>'
                f'<h1>How to add an MCP server to {esc(c["name"])}</h1>'
                f'<p class="lead" style="margin-top:14px">{_guide_lead(c)}</p></div>'
                f'<div class="answer" id="summary" style="margin-top:24px"><div class="lbl"><span class="dot"></span>Short answer</div><p>{_guide_answer(c) if c["slug"] == "claude-code" else _flags(_guide_answer(c))}</p></div>'
                f'<div class="stack" style="margin-top:24px"><!-- class="step" -->{guide_steps}</div>'
                + questions
                + f'<p class="run-note howto-note">Checked against <a href="{esc(c["doc"])}" rel="noopener">{esc(c["name"])}\'s official MCP documentation</a> on {shell.human_day(CHECKED)}.</p>'
                + (f'<section class="d-card" id="examples"><h2 class="d-h">Copy-paste examples</h2>{examples}</section>' if examples else "")
                + '</div>'
                f'<aside class="stack hide-m" style="position:sticky;top:84px"><div class="card"><b>On this page</b>'
                f'<div class="toc" style="margin-top:12px"><a class="on" href="#summary">Short answer</a><a href="#step-1">1 · Pick a server</a><a href="#step-2">2 · Add it</a><a href="#step-3">3 · Check it</a><a href="#step-4">4 · Fix errors</a><a href="#faq">Questions</a></div></div>'
                f'<div class="card"><b>Other AI apps</b><div class="chips" style="margin-top:12px">'
                + "".join(f'<a class="pill ai{" on" if slug == c["slug"] else ""}" href="/guides/{"add-mcp-server-to-" + slug if slug else "mcp-config-json"}/"{" aria-current=\"page\"" if slug == c["slug"] else ""}>{esc(name)}</a>' for name, slug in pills)
                + '</div></div></aside></div></div>')
        urls.append((_write(static, f"guides/add-mcp-server-to-{c['slug']}/", title, desc, None, body, c["name"], [faq], show_crumbs=False), day))
        index_links.append((f"/guides/add-mcp-server-to-{c['slug']}/", f"Add an MCP server to {c['name']}"))
        continue
        body = (f'<span class="kicker">Guide · checked {shell.human_day(CHECKED)}</span>'
                f'<div class="answer" id="summary"><div class="lbl"><span class="dot"></span>Short answer</div><p>{_flags(answer)}</p></div>'
                f'<section class="d-card" id="steps"><h2 class="d-h">Steps</h2>{steps}'
                f'<p class="run-note howto-note">Checked against <a href="{esc(c["doc"])}" rel="noopener">{esc(c["name"])}\'s official MCP documentation</a> on {shell.human_day(CHECKED)}.</p></section>'
                + (f'<section class="d-card" id="examples"><h2 class="d-h">Copy-paste examples</h2>{examples}</section>' if examples else "")
                + '<section class="d-card"><h2 class="d-h">Find a server</h2><p>Every server page on getmcpindex has a ready-made setup for '
                  f'{esc(c["name"])} under <strong>Set up in your MCP client</strong>. <a href="/#index">Search all servers</a>, browse <a href="/categories/">categories</a> or <a href="/remote/">remote servers</a>.</p></section>')
        urls.append((_write(static, f"guides/add-mcp-server-to-{c['slug']}/", title, desc, f"How to add an MCP server to {c['name']}", body, c["name"], [faq]), day))
        index_links.append((f"/guides/add-mcp-server-to-{c['slug']}/", f"Add an MCP server to {c['name']}"))

    # Config JSON reference
    sections = ""
    for c in CLIENTS:
        blocks = [b for ex in (local, remote) if ex for b in _blocks(ex, c["labels"]) if "JSON" in b[0] or "toml" in b[0]]
        if blocks:
            sections += f'<h2 class="d-h" style="margin-top:22px">{esc(c["name"])}</h2>' + "".join(_code(l, cd) for l, cd in blocks)
    urls.append((_write(static, "guides/mcp-config-json/", "MCP Config JSON Examples for Every Client" + SUFFIX,
                        clamp(f"mcpServers JSON, opencode.json and Codex config.toml examples for local and remote MCP servers, checked against each client's docs on {CHECKED}."),
                        "MCP config JSON examples", f'<p class="d-desc" id="summary"><strong>Claude Desktop and Cursor read an <code>mcpServers</code> JSON object; OpenCode uses an <code>mcp</code> object in <code>opencode.json</code>; Codex uses <code>[mcp_servers.&lt;name&gt;]</code> tables in <code>~/.codex/config.toml</code>.</strong> Real examples below, generated from registry declarations.</p><section class="d-card">{sections}</section>',
                        "MCP config JSON"), day))
    index_links.append(("/guides/mcp-config-json/", "MCP config JSON examples"))

    # Explainers with dated counts
    listed = data["servers"]
    rem = sum(1 for x in listed if x.get("transport") == "Remote")
    loc = sum(1 for x in listed if x.get("transport") == "Local")
    what = ('<div class="fold"><div class="side"><article style="min-width:0">'
            '<div class="crumbs"><a href="/">Home</a><i>/</i><a href="/guides/">Guides</a><i>/</i><span>What is an MCP server</span></div>'
            '<div style="margin-top:20px;max-width:860px"><span class="kicker">Explainer · 6 min · Dec 1, 2026</span>'
            '<h1>What is an MCP server?</h1><p class="lead" style="margin-top:14px">A small program that gives an AI app a new ability, like reading your database or driving a browser, through one standard plug.</p></div>'
            '<div class="answer" id="one" style="margin-top:24px"><div class="lbl"><span class="dot"></span>In one sentence</div>'
            '<p>An MCP server exposes <b>tools</b>, <b>prompts</b> and <b>resources</b> over the Model Context Protocol, so any compatible AI app (Claude Code, Cursor, ChatGPT, Codex, Gemini, Windsurf) can use them without custom glue code.</p></div>'
            f'<div class="prose" id="how" style="margin-top:32px"><h2>How it works</h2><p>Your AI app is the <b>client</b>. It starts or connects to a server, asks what it can do, and calls those tools when it needs them. Local servers run on your computer over stdio. Remote servers run on the publisher\'s machines over HTTP.</p>'
            '<pre class="blk">{\n  <span class="k">"mcpServers"</span>: {\n    <span class="k">"playwright"</span>: {\n      <span class="k">"command"</span>: <span class="s">"npx"</span>,\n      <span class="k">"args"</span>: [\n        <span class="s">"-y"</span>,\n        <span class="s">"@playwright/mcp@latest"</span>,\n        <span class="s">"--headless"</span>\n      ]\n    }\n  }\n}</pre>'
            f'<h2 id="where">Local or remote?</h2><p>Of the {data["server_count"] if isinstance(data.get("server_count"), int) else len(listed):,} servers updated in the last 30 days, <b class="n">{data["remote_count"] if isinstance(data.get("remote_count"), int) else rem:,}</b> are remote and <b class="n">{data["local_count"] if isinstance(data.get("local_count"), int) else loc:,}</b> are local. Remote is easier; local keeps data on your machine.</p>'
            '<h2 id="safe">Is it safe?</h2><p>A registry listing proves who published a server, not that its code is safe. Prefer official namespaces, read-only roles and the smallest scope that works.</p></div></article>'
            '<aside class="stack hide-m" style="position:sticky;top:84px"><div class="card"><b>On this page</b><div class="toc" style="margin-top:12px"><a class="on" href="#one">In one sentence</a><a href="#how">How it works</a><a href="#where">Local or remote?</a><a href="#safe">Is it safe?</a></div></div>'
            '<div class="card"><b>Try one now</b><p class="muted" style="font-size:14px;margin-top:6px">Most installed this week</p><div style="margin-top:10px">' + _cmd("npx -y @playwright/mcp") + '</div></div></aside></div></div>')
    faq = _faq([("What is an MCP server?", "A program that gives AI applications access to tools and data through the open Model Context Protocol."),
                ("Does ChatGPT use MCP?", "Yes. ChatGPT can add MCP servers under Settings, MCP servers, as STDIO commands or Streamable HTTP URLs."),
                ("How many MCP servers are there?", f"As of {day}, the official MCP registry lists {data['registry_records']:,} server records, {len(listed):,} of them active and updated in the last 30 days.")])
    urls.append((_write(static, "guides/what-is-an-mcp-server/", "What Is an MCP Server? Plain-English Guide" + SUFFIX,
                        clamp(f"What an MCP server is, how AI apps like Claude, ChatGPT and Cursor use it, and how many exist: {len(listed):,} active in the official registry as of {day}."),
                        None, what, "What is an MCP server?", [faq], show_crumbs=False), day))
    lvr = (f'<p class="d-desc" id="summary"><strong>A local MCP server is a package you install and your AI app starts on your machine over stdio; a remote MCP server is hosted by its publisher and reached over HTTP by URL.</strong> '
           f'As of {esc(day)}, {rem:,} of the {len(listed):,} recently updated servers in the official registry are remote and {loc:,} are local.</p>'
           '<section class="d-card"><h2 class="d-h">Which should I use?</h2><ul class="steps">'
           '<li><strong>Local</strong> when the server needs your files, your terminal or software on your computer, or you want data to stay on your machine.</li>'
           '<li><strong>Remote</strong> when the service already lives online (SaaS APIs), you want nothing to install, or you use an app that only connects by URL.</li>'
           '<li>Some servers offer both; their pages on getmcpindex show both setups.</li></ul></section>'
           '<p><a href="/remote/">Browse remote MCP servers</a> · <a href="/#index">Search all servers</a></p>')
    urls.append((_write(static, "guides/local-vs-remote-mcp-servers/", "Local vs Remote MCP Servers: Which to Use" + SUFFIX,
                        clamp(f"Local MCP servers run on your machine over stdio; remote ones are hosted and reached by URL. {rem:,} of {len(listed):,} active registry servers are remote as of {day}."),
                        "Local vs remote MCP servers", lvr, "Local vs remote"), day))
    index_links += [("/guides/what-is-an-mcp-server/", "What is an MCP server?"), ("/guides/local-vs-remote-mcp-servers/", "Local vs remote MCP servers")]

    # No-API-key servers ("free mcp servers" searches): declare no required secret.
    nokey = []
    for x in listed:
        s = client_setup(x)
        if not s or s.get("blocked") or not s.get("blocks"):
            continue
        decl = s.get("env") or s.get("headers") or []
        if not any(d.get("isRequired") and d.get("isSecret") for d in decl) and not text_auth_methods(x):
            nokey.append(x)
    body = (f'<p class="d-desc" id="summary"><strong>As of {esc(day)}, {len(nokey):,} recently updated servers in the official MCP registry declare no required secret '
            '(no API key or token in their install or connection settings).</strong> That is a registry declaration, not a price: some still need a sign-in (OAuth) or a paid account at the provider.</p>'
            f'<section class="d-card"><h2 class="d-h">Newest servers with no declared API key <span class="d-h-n">{len(nokey):,}</span></h2><div class="rows">{ads.feed(row(x) for x in nokey[:120])}</div></section>')
    free_title = next(x for x in (f"Free MCP Servers: {len(nokey):,} With No API Key" + SUFFIX, "Free MCP Servers With No API Key" + SUFFIX) if len(x) <= 60)
    urls.append((_write(static, "guides/free-mcp-servers/", free_title,
                        clamp(f"{len(nokey):,} MCP servers in the official registry declare no required API key or token as of {day}. Some may still need sign-in or a paid account."),
                        "MCP servers with no API key required", body, "No API key"), day))
    index_links.append(("/guides/free-mcp-servers/", "MCP servers with no API key"))

    hints = {"claude-code": "claude mcp add", "cursor": "~/.cursor/mcp.json", "codex": "codex mcp add",
             "chatgpt": "Settings → MCP servers", "gemini-cli": "gemini mcp add", "claude-desktop": "claude_desktop_config.json",
             "opencode": "opencode.json"}
    shown = [next(c for c in CLIENTS if c["slug"] == s) for s in ("claude-code", "cursor", "codex", "chatgpt", "gemini-cli")]
    cards = "".join(
        f'<a class="card" href="/guides/add-mcp-server-to-{c["slug"]}/"><span class="pill ai on" style="pointer-events:none">{esc(c["name"])}</span>'
        f'<h3 style="margin-top:14px">How to {"connect" if c["slug"]=="chatgpt" else "add"} an MCP server to {esc(c["name"])}</h3>'
        f'<div class="mono dim" style="font-size:13px;margin-top:10px">{esc(hints[c["slug"]])}</div>'
        f'<span class="link">Read guide →</span></a>' for c in shown)
    cards += ('<a class="card" href="/guides/mcp-config-json/"><span class="pill ai on" style="pointer-events:none">Windsurf</span>'
              '<h3 style="margin-top:14px">How to add an MCP server to Windsurf</h3>'
              '<div class="mono dim" style="font-size:13px;margin-top:10px">mcp_config.json</div>'
              '<span class="link">Read guide →</span></a>')
    explainers = [
        ("/guides/what-is-an-mcp-server/", "What is an MCP server?", "Plain-English explainer, 6 min"),
        ("/guides/mcp-config-json/", "MCP config JSON, explained", "Every field in mcp.json"),
        ("/guides/local-vs-remote-mcp-servers/", "Local vs remote MCP servers", "stdio vs HTTP, and when to pick each"),
        ("/guides/free-mcp-servers/", "MCP servers with no API key", "What the registry declares, and what it does not check"),
        ("/best-mcp-servers/", "Best MCP servers, ranked", "Weekly, by real installs"),
        ("/stats/", "MCP registry stats", "State of the ecosystem"),
    ]
    rows = "".join(
        f'<a class="row" href="{u}" style="grid-template-columns:minmax(0,1fr) auto"><div class="nm"><b>{esc(t)}</b><p>{esc(d)}</p></div>'
        f'<div class="meta">{shell.ICON_EXT}</div></a>'
        for u, t, d in explainers)
    guide_body = (f'<div class="fold"><div style="margin-top:20px;max-width:860px"><span class="kicker">Setup guides</span>'
                  f'<h1>Add any MCP server to <em>your</em> AI app</h1>'
                  f'<p class="lead" style="margin-top:14px">Step-by-step, copy-paste setup for each AI app, plus short explainers. Checked against each app\'s docs on {shell.human_day(CHECKED)}.</p></div>'
                  f'<div class="sec" style="padding-top:32px"><h2>By AI app</h2><div class="grid g3 gcards" style="margin-top:16px">{cards}</div></div>'
                  f'<div class="sec" style="padding-top:40px"><h2>Explainers</h2><div class="list" style="margin-top:16px">{rows}</div></div></div>')
    urls.append((_write(static, "guides/", "MCP Server Guides: Install, Config & Basics" + SUFFIX,
                        clamp(f"How to add MCP servers to Claude Code, Claude Desktop, Cursor, Codex, Gemini CLI, OpenCode and ChatGPT, plus config JSON and MCP basics. Checked {CHECKED}."),
                        None, guide_body, "Guides"), day))
    return urls
