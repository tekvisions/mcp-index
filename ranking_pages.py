"""Ranking and explainer hubs: /top-mcp-servers/, /new-mcp-servers/, /mcp-clients/,
/model-context-protocol/ and /what-is-webmcp/.

Rankings are rebuilt from each day's snapshot rows. Stars come from the GitHub signal
(one rank per repository), installs from npm. A server with no count is not given one.
"""
import pathlib

import shell
from hubs import SITE, clamp, dn, esc, most_starred, page

TOP_N = 100
NEW_N = 50


def _faq_ld(pairs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def _faq_html(pairs):
    return ('<section class="d-card" id="faq"><h2 class="d-h">Questions</h2>'
            + "".join(f'<h3 class="faq-q">{esc(q)}</h3><p>{esc(a)}</p>' for q, a in pairs) + "</section>")


def _items(name, entries):
    """entries: [(name, url)] in rank order."""
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name, "numberOfItems": len(entries),
            "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "url": u} for i, (n, u) in enumerate(entries, 1)]}


def _stamp(day):
    return f'<time datetime="{esc(day)}">{esc(shell.human_day(day))}</time>'


def _hero(kicker, h1, lead, answer):
    return (f'<div class="fold"><div style="margin-top:20px;max-width:860px"><span class="kicker">{kicker}</span>'
            f'<h1>{h1}</h1><p class="lead" style="margin-top:14px">{lead}</p></div>'
            f'<p class="d-desc" id="answer" style="margin-top:16px"><strong>{esc(answer)}</strong></p></div>')


def _sources(links):
    return ('<section class="d-card" id="sources"><h2 class="d-h">Sources</h2><div class="tp-prose"><ol>'
            + "".join(f'<li><a href="{esc(u)}" rel="noopener">{esc(n)}</a></li>' for n, u in links) + "</ol></div></section>")


def _write(static, rel, title, desc, crumb, body, extra, mid=None):
    url = f"{SITE}/{rel}"
    dest = pathlib.Path(static) / rel / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    crumbs = [("Home", SITE + "/")] + ([mid] if mid else []) + [(crumb, url)]
    dest.write_text(page(title, desc, url, crumbs, body, extra))
    return url


def _table(rows, first_col="Stars"):
    """rows: [(server, stars or None)] already in rank order."""
    out = []
    for i, (x, stars) in enumerate(rows, 1):
        npm = f'{x["npm_weekly"]:,}' if isinstance(x.get("npm_weekly"), int) else '<span class="dim">No npm count</span>'
        st = f"{stars:,}" if isinstance(stars, int) else '<span class="dim">No repo stars</span>'
        when = (x.get("published_at") if first_col == "New" else x.get("updated_at")) or ""
        out.append(f'<tr><td class="num">{i}</td><td><a href="/s/{esc(x["slug"])}"><b>{esc(dn(x))}</b></a>'
                   f'<div class="ns">{esc(x["name"])}</div></td><td class="num">{st}</td>'
                   f'<td class="num hide-m">{npm}</td><td class="hide-m">{esc(x.get("transport") or "Not declared")}</td>'
                   f'<td class="hide-m">{_stamp(when[:10]) if when else "Not recorded"}</td></tr>')
    head = ('<thead><tr><th scope="col" class="num">#</th><th scope="col">Server</th><th scope="col" class="num">GitHub stars</th>'
            '<th scope="col" class="num hide-m">npm / week</th><th scope="col" class="hide-m">Transport</th>'
            f'<th scope="col" class="hide-m">{"First published" if first_col == "New" else "Updated"}</th></tr></thead>')
    return f'<div class="tbl-wrap"><table class="stats">{head}<tbody>{"".join(out)}</tbody></table></div>'


def _top(static, data, rows, day):
    ranked = most_starred(rows, TOP_N)
    fetched = next(((x.get("github") or {}).get("fetched") for x, _, _ in ranked if (x.get("github") or {}).get("fetched")), day)
    lead3 = ", ".join(f"{dn(x)} ({s:,} stars)" for x, s, _ in ranked[:3])
    answer = (f"As of {day}, the most starred MCP servers in the official registry are {lead3}. "
              f"This list ranks the top {len(ranked)} by GitHub stars on their source repository, counted once per repository."
              if ranked else f"As of {day}, no listed server has a GitHub star count in this snapshot, so there is no ranking to show.")
    faq = [
        ("What is the most popular MCP server?",
         f"By GitHub stars, {dn(ranked[0][0])} leads with {ranked[0][1]:,} stars as of {day}." if ranked else f"This snapshot has no star counts as of {day}."),
        ("How is the top 100 ranked?",
         "By GitHub stars on each server's source repository, read from the GitHub API and dated. A repository shared by several servers is ranked once. Servers with no public GitHub repository are not ranked."),
        ("How often is this list updated?",
         "Every day, when getmcpindex rebuilds from the official MCP registry. Star counts are refreshed at least weekly."),
        ("Is a high star count a quality or safety rating?",
         "No. Stars measure developer attention. Check the publisher, permissions and source on each server page before you install."),
    ]
    body = (_hero(f"Updated daily · GitHub stars as of {_stamp(fetched)}", "Top 100 MCP servers, <em>ranked by GitHub stars</em>",
                  f"The most starred servers among {len(rows):,} active, recently updated servers in the official MCP registry. Snapshot {_stamp(day)}.", answer)
            + f'<section class="d-card" id="ranking"><h2 class="d-h">The top {len(ranked)}</h2>{_table([(x, s) for x, s, _ in ranked])}'
            '<p class="run-note">Stars belong to a repository, so a monorepo appears once. Weekly npm downloads are shown where the server owns its npm package. See also <a href="/best-mcp-servers/">best MCP servers by weekly installs</a> and <a href="/new-mcp-servers/">new MCP servers this week</a>.</p></section>'
            + _faq_html(faq))
    title = "Top 100 MCP Servers by GitHub Stars" + shell.SUFFIX
    desc = clamp(f"The top 100 MCP servers ranked by GitHub stars, rebuilt daily from the official MCP registry. Updated {day}. Leaders: {', '.join(dn(x) for x, _, _ in ranked[:3]) or 'none yet'}.")
    items = _items("Top MCP servers by GitHub stars", [(dn(x), f"{SITE}/s/{x['slug']}") for x, _, _ in ranked])
    return _write(static, "top-mcp-servers/", title, desc, "Top 100 MCP servers", body, [items, _faq_ld(faq)])


def _new(static, data, rows, day):
    fresh = [x for x in rows if x.get("is_new")]
    stars = lambda x: (x.get("github") or {}).get("stars") if isinstance((x.get("github") or {}).get("stars"), int) else None
    fresh.sort(key=lambda x: (-(stars(x) or -1), -(x.get("npm_weekly") or 0), "" if not x.get("published_at") else "~" + x["published_at"], x["name"]))
    fresh.sort(key=lambda x: (stars(x) is None, -(stars(x) or 0), -(x.get("npm_weekly") or 0)))
    shown = fresh[:NEW_N]
    today = sum(1 for x in fresh if (x.get("published_at") or "")[:10] == day)
    if fresh:
        answer = (f"As of {day}, {len(fresh):,} servers were first published to the official MCP registry in the last 7 days, and {today:,} "
                  f"{'was' if today == 1 else 'were'} first published on {shell.human_day(day)}. They are ranked here by GitHub stars, then weekly npm downloads.")
        table = _table([(x, stars(x)) for x in shown], first_col="New")
    else:
        answer = f"No server in this snapshot was first published in the last 7 days, as of {day}."
        table = f"<p>{esc(answer)}</p>"
    faq = [
        ("What are the newest MCP servers?",
         f"As of {day}, the newest servers are the {len(fresh):,} first published to the official registry in the last 7 days, listed on this page." if fresh else answer),
        ("How are new MCP servers ranked?",
         "By GitHub stars on the source repository, then weekly npm downloads. A new server with neither is listed after those that have them, not given a score."),
        ("How often is this page updated?",
         "Every day. The page is rebuilt from a complete read of the official MCP registry, so a server drops off after 7 days."),
    ]
    body = (_hero(f"Updated daily · snapshot {_stamp(day)}", "New MCP servers <em>this week</em>",
                  "Servers first published to the official MCP registry in the last 7 days, most starred first.", answer)
            + f'<section class="d-card" id="ranking"><h2 class="d-h">First published in the last 7 days</h2>{table}'
            '<p class="run-note">A new listing is a publisher declaration, not a review. See the <a href="/top-mcp-servers/">top 100 MCP servers</a> for established projects.</p></section>'
            + _faq_html(faq))
    title = "New MCP Servers This Week, Ranked by Stars" + shell.SUFFIX
    desc = clamp(f"New MCP servers first published to the official registry in the last 7 days, ranked by GitHub stars and npm installs. {len(fresh):,} new as of {day}, rebuilt daily.")
    items = _items("New MCP servers this week", [(dn(x), f"{SITE}/s/{x['slug']}") for x in shown])
    return _write(static, "new-mcp-servers/", title, desc, "New MCP servers", body, [items, _faq_ld(faq)])


# (name, maker, local stdio, remote HTTP, how, guide slug, app hub, docs)
CLIENTS = (
    ("Claude Code", "Anthropic", "Yes", "Yes", "claude mcp add", "claude-code", "/claude-code/", "https://docs.anthropic.com/en/docs/claude-code/mcp"),
    ("Claude Desktop", "Anthropic", "Yes", "Yes, as connectors", "claude_desktop_config.json", "claude-desktop", None, "https://modelcontextprotocol.io/quickstart/user"),
    ("Cursor", "Anysphere", "Yes", "Yes", ".cursor/mcp.json", "cursor", "/cursor/", "https://docs.cursor.com/context/model-context-protocol"),
    ("Codex", "OpenAI", "Yes", "Yes", "codex mcp add or ~/.codex/config.toml", "codex", "/codex/", "https://developers.openai.com/codex/mcp"),
    ("ChatGPT", "OpenAI", "No", "Yes", "Settings, connectors (developer mode)", "chatgpt", "/chatgpt/", "https://platform.openai.com/docs/guides/developer-mode"),
    ("Gemini CLI", "Google", "Yes", "Yes", "gemini mcp add or settings.json", "gemini-cli", "/gemini/", "https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md"),
    ("OpenCode", "SST", "Yes", "Yes", "opencode.json", "opencode", None, "https://opencode.ai/docs/mcp-servers/"),
)


def _clients(static, data, rows, day):
    remote = sum(1 for x in rows if x.get("transport") == "Remote")
    local = sum(1 for x in rows if x.get("transport") == "Local")
    answer = ("An MCP client is the part of an AI app that connects to MCP servers. The app (the host) runs one client per server, "
              "discovers the server's tools, and calls them for the model. Claude Code, Claude Desktop, Cursor, Codex, ChatGPT, Gemini CLI and OpenCode are all MCP clients.")
    trs = "".join(
        f'<tr><td><b>{esc(n)}</b><div class="ns">{esc(m)}</div></td><td>{esc(lo)}</td><td>{esc(re_)}</td>'
        f'<td class="hide-m"><span class="ic">{esc(how)}</span></td>'
        f'<td><a href="/guides/add-mcp-server-to-{g}/">Setup guide</a>' + (f' · <a href="{hub}">Servers</a>' if hub else "") + "</td></tr>"
        for n, m, lo, re_, how, g, hub, _ in CLIENTS)
    table = ('<div class="tbl-wrap"><table class="stats"><thead><tr><th scope="col">Client</th><th scope="col">Local (stdio)</th>'
             '<th scope="col">Remote (HTTP)</th><th scope="col" class="hide-m">Where you add servers</th><th scope="col">Guides</th></tr></thead>'
             f"<tbody>{trs}</tbody></table></div>")
    faq = [
        ("What is an MCP client?", answer),
        ("What is the difference between an MCP host, client and server?",
         "The host is the AI app you use. The client is the connector inside it that speaks MCP to one server. The server exposes tools, resources and prompts. One host can run many clients at once."),
        ("Which MCP client supports remote servers?",
         "All seven in this table can connect to a remote server over HTTP. ChatGPT only connects to remote servers; the others can also start a local server over stdio."),
        ("How many servers can these clients connect to?",
         f"As of {day}, the official registry lists {len(rows):,} active, recently updated servers: {remote:,} remote and {local:,} local."),
    ]
    body = (_hero(f"Reviewed {_stamp(day)}", "MCP clients: <em>the apps that connect to MCP servers</em>",
                  "Which AI apps can use MCP servers, how each one connects, and where to paste a server.", answer)
            + f'<section class="d-card" id="clients"><h2 class="d-h">MCP clients compared</h2>{table}'
            '<p class="run-note">Support is taken from each client\'s own documentation, linked below. Plans and menus change, so check the linked docs before you rely on a feature.</p></section>'
            + '<section class="d-card" id="how"><h2 class="d-h">How a client works</h2><p>When the app starts, its client opens a connection to each configured server, either by launching a local program and talking over stdin and stdout, or by calling a URL over Streamable HTTP. '
              'The two sides agree on a protocol version and capabilities, then the client lists the server\'s tools, resources and prompts and offers them to the model. '
              'When the model picks a tool, the client sends the call and returns the result. Read <a href="/model-context-protocol/">the Model Context Protocol explained</a> and <a href="/guides/local-vs-remote-mcp-servers/">local vs remote servers</a> for more.</p></section>'
            + _faq_html(faq)
            + _sources([(f"{n} MCP documentation", u) for n, *_, u in CLIENTS] + [("MCP specification: architecture", "https://modelcontextprotocol.io/specification/2025-06-18/architecture")]))
    title = "MCP Clients: Apps That Support MCP Servers" + shell.SUFFIX
    desc = clamp("MCP clients compared: Claude Code, Claude Desktop, Cursor, Codex, ChatGPT, Gemini CLI and OpenCode, with local and remote support and a setup guide for each.")
    items = _items("MCP clients", [(n, f"{SITE}/guides/add-mcp-server-to-{g}/") for n, _, _, _, _, g, _, _ in CLIENTS])
    return _write(static, "mcp-clients/", title, desc, "MCP clients", body, [items, _faq_ld(faq)], mid=("Guides", SITE + "/guides/"))


def _article(headline, url, day, about):
    return {"@context": "https://schema.org", "@type": "TechArticle", "headline": headline, "url": url, "dateModified": day,
            "about": about, "author": {"@type": "Organization", "name": "Kymata Labs", "url": "https://kymatalabs.com/"},
            "publisher": {"@type": "Organization", "name": "Kymata Labs", "url": "https://kymatalabs.com/"}}


def _mini_list(ranked):
    return ('<ol class="used">' + "".join(
        f'<li><a href="/s/{esc(x["slug"])}">{esc(dn(x))}</a> <span class="ns">{esc(x["name"])}</span> <span class="used-n">{s:,} GitHub stars</span></li>'
        for x, s, _ in ranked) + "</ol>")


def _mcp(static, data, rows, day):
    total = data.get("registry_records") if isinstance(data.get("registry_records"), int) else len(rows)
    ranked = most_starred(rows, 10)
    answer = ("The Model Context Protocol (MCP) is an open standard that lets AI applications connect to outside tools and data through one common interface. "
              "Anthropic released it in November 2024. An AI app runs an MCP client, and each tool or data source is wrapped in an MCP server that the client can discover and call.")
    sections = [
        ("parts", "Hosts, clients and servers",
         "<p>MCP uses a client and server design. The <b>host</b> is the AI app, such as Claude Code, Cursor or ChatGPT. Inside it, a <b>client</b> holds one connection to one <b>server</b>. "
         "A server is a small program or web service that exposes what it can do. See <a href=\"/mcp-clients/\">MCP clients</a> for the apps that support it.</p>"),
        ("primitives", "What a server can offer",
         "<p>Servers offer three kinds of things. <b>Tools</b> are functions the model can call, such as running a query or opening a pull request. <b>Resources</b> are data the app can read, such as files or records. "
         "<b>Prompts</b> are reusable templates a user can pick. Clients can offer features back to servers, such as <b>sampling</b> (asking the host model for a completion), <b>roots</b> (which folders a server may use) and <b>elicitation</b> (asking the user for input).</p>"),
        ("wire", "How it talks",
         "<p>Messages are JSON-RPC 2.0. A local server runs on your machine and talks over <b>stdio</b>. A remote server is a URL that talks over <b>Streamable HTTP</b>, which replaced the older HTTP with SSE transport in the 2025-03-26 revision. "
         "Remote servers can require OAuth 2.1 authorization. The two sides first agree on a protocol version and their capabilities, then the client lists and calls tools.</p>"),
        ("versions", "Versions and governance",
         "<p>The specification is dated by revision: 2024-11-05 (first public release), 2025-03-26, 2025-06-18 and 2025-11-25. Official SDKs exist for TypeScript, Python, Java, Kotlin, C#, Go, Rust, Swift and other languages. "
         "In December 2025 Anthropic contributed MCP to the Agentic AI Foundation, a directed fund under the Linux Foundation. The official MCP registry, launched in preview in September 2025, is the public list of servers that getmcpindex reads every day.</p>"),
        ("registry", "MCP by the numbers",
         f"<p>As of {_stamp(day)}, the official registry holds {total:,} latest-version server records, and {len(rows):,} active servers were updated in the last 30 days. Full counts are on <a href=\"/stats/\">registry stats</a>. The most starred servers right now:</p>"
         + (_mini_list(ranked) if ranked else "<p>No star counts in this snapshot.</p>") + '<p><a href="/top-mcp-servers/">See the top 100 MCP servers</a>.</p>'),
    ]
    faq = [
        ("What is MCP in AI?", answer),
        ("Who created the Model Context Protocol?",
         "Anthropic introduced MCP as an open standard in November 2024. In December 2025 it was contributed to the Agentic AI Foundation under the Linux Foundation, and it is developed in the open with contributors from many companies."),
        ("Is MCP an API?",
         "MCP is a protocol, not a single API. It standardizes how any AI app talks to any tool server, so one server works in every client that supports MCP instead of needing a custom integration per app."),
        ("What is the difference between MCP and WebMCP?",
         "MCP connects AI apps to servers over stdio or HTTP. WebMCP is a separate browser proposal that lets a web page register its own JavaScript functions as tools for an AI agent in the browser."),
    ]
    body = (_hero(f"Explainer · reviewed {_stamp(day)}", "The Model Context Protocol, <em>explained</em>",
                  "What MCP is, how hosts, clients and servers fit together, and where the standard is today.", answer)
            + "".join(f'<section class="d-card" id="{sid}"><h2 class="d-h">{esc(t)}</h2>{inner}</section>' for sid, t, inner in sections)
            + _faq_html(faq)
            + _sources([("MCP specification", "https://modelcontextprotocol.io/specification/"),
                        ("Anthropic: Introducing the Model Context Protocol (Nov 25, 2024)", "https://www.anthropic.com/news/model-context-protocol"),
                        ("Anthropic: Donating MCP and establishing the Agentic AI Foundation", "https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation"),
                        ("Official MCP registry", "https://registry.modelcontextprotocol.io/"),
                        ("Specification changelog, 2025-03-26 (Streamable HTTP)", "https://modelcontextprotocol.io/specification/2025-03-26/changelog")]))
    url = SITE + "/model-context-protocol/"
    title = "What Is the Model Context Protocol (MCP)?" + shell.SUFFIX
    desc = clamp("What is MCP? The Model Context Protocol explained: hosts, clients and servers, tools and resources, stdio and HTTP transports, versions, with live registry counts.")
    items = _items("Most starred MCP servers", [(dn(x), f"{SITE}/s/{x['slug']}") for x, _, _ in ranked])
    return _write(static, "model-context-protocol/", title, desc, "Model Context Protocol", body,
                  [_article("The Model Context Protocol, explained", url, day, "Model Context Protocol"), items, _faq_ld(faq)], mid=("Guides", SITE + "/guides/"))


BROWSER_WORDS = ("browser", "playwright", "puppeteer", "chrome", "selenium", "webdriver")


def _webmcp(static, data, rows, day):
    def browserish(x):
        t = f'{x.get("title") or ""} {x.get("name") or ""} {x.get("description") or ""}'.lower()
        return any(w in t for w in BROWSER_WORDS)
    ranked = most_starred([x for x in rows if browserish(x)], 10)
    answer = ("WebMCP is a proposed browser standard that lets a web page register its own JavaScript functions as tools that an AI agent in the browser can discover and call, "
              "through navigator.modelContext. It is incubated in the W3C Web Machine Learning Community Group and is a draft, not a finished web standard.")
    code = ('navigator.modelContext.registerTool({\n  name: "add_to_cart",\n  description: "Add a product to the cart",\n'
            '  inputSchema: { type: "object", properties: { sku: { type: "string" } }, required: ["sku"] },\n'
            '  async execute({ sku }) { await cart.add(sku); return { content: [{ type: "text", text: "Added " + sku }] }; }\n});')
    sections = [
        ("how", "How WebMCP works",
         "<p>A page describes each tool with a name, a plain description and a JSON Schema for its input, then hands the browser a function to run. An agent built into the browser, or an extension, reads that list and calls the tool. "
         "The function runs in the page with the user's existing session, and the user sees the page update as it happens. The API shape is still changing, so treat this sketch from the explainer as illustrative:</p>"
         f'<pre class="code"><code tabindex="0">{esc(code)}</code></pre>'),
        ("vs", "WebMCP vs MCP",
         "<p><b>MCP</b> connects an AI app to a server, local over stdio or remote over HTTP, and works without a browser. <b>WebMCP</b> keeps the tools inside a web page, borrows the MCP tool format, and needs no separate server. "
         "They are complementary: a service can ship an MCP server for desktop and coding agents and WebMCP tools for agents working in the browser. Read <a href=\"/model-context-protocol/\">the Model Context Protocol explained</a>.</p>"),
        ("status", "Status",
         f"<p>As of {_stamp(day)}, WebMCP is a Community Group draft with an explainer and a draft specification from the Web Machine Learning Community Group. It is not a W3C Recommendation, and support depends on each browser. "
         "Until pages ship WebMCP tools, agents that need a website use a browser automation MCP server instead. The most starred ones in the official registry right now:</p>"
         + (_mini_list(ranked) if ranked else "<p>No browser automation server in this snapshot has a star count.</p>")),
    ]
    faq = [
        ("What is WebMCP?", answer),
        ("Is WebMCP the same as MCP?",
         "No. MCP connects AI apps to servers over stdio or HTTP. WebMCP is a browser API that lets a page expose tools to an agent in the browser, reusing MCP's tool format."),
        ("Can I use WebMCP today?",
         "Only experimentally. It is a Community Group draft and browser support is limited and changing. Check the WebMCP explainer for current status before building on it."),
    ]
    body = (_hero(f"Explainer · reviewed {_stamp(day)}", "What is <em>WebMCP</em>?",
                  "The browser proposal that lets websites offer tools to AI agents, and how it differs from MCP.", answer)
            + "".join(f'<section class="d-card" id="{sid}"><h2 class="d-h">{esc(t)}</h2>{inner}</section>' for sid, t, inner in sections)
            + _faq_html(faq)
            + _sources([("WebMCP explainer (webmachinelearning/webmcp)", "https://github.com/webmachinelearning/webmcp"),
                        ("WebMCP draft specification", "https://webmachinelearning.github.io/webmcp/"),
                        ("W3C Web Machine Learning Community Group", "https://www.w3.org/community/webmachinelearning/"),
                        ("MCP specification", "https://modelcontextprotocol.io/specification/")]))
    url = SITE + "/what-is-webmcp/"
    title = "What Is WebMCP? Web Tools for AI Agents" + shell.SUFFIX
    desc = clamp("What is WebMCP? A proposed browser API, navigator.modelContext, that lets web pages register tools for AI agents. How it works, how it differs from MCP, and its status.")
    items = _items("Most starred browser automation MCP servers", [(dn(x), f"{SITE}/s/{x['slug']}") for x, _, _ in ranked])
    return _write(static, "what-is-webmcp/", title, desc, "What is WebMCP", body,
                  [_article("What is WebMCP?", url, day, "WebMCP"), items, _faq_ld(faq)], mid=("Guides", SITE + "/guides/"))


def write(static, data):
    shell.bind(data)
    day = data["generated_date"]
    rows = data["servers"]
    return [(f(static, data, rows, day), day) for f in (_top, _new, _clients, _mcp, _webmcp)]
