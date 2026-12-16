"""Build a small static site so the Concept D gate can render every page type."""
import json
import pathlib
import shutil
import sys

import ai_page
import build_data
import guides
import hubs
import intent_pages
import ranking_pages
import state_report
import badge_page
import trust_pages
from render_catalog import render

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _srv(**kw):
    base = {"transport": "Local", "updated_at": "2026-11-18T00:00:00Z", "npm_fetched": "2026-12-02",
            "registries": ["npm"], "version": "1.0.0",
            "github": {"stars": 100, "forks": 10, "pushed_at": "2026-12-01T00:00:00Z", "license": "MIT", "fetched": "2026-12-02"}}
    base.update(kw)
    if "packages" not in base and base.get("transport") != "Remote":
        ident = base.get("pkg") or base["name"].split("/")[-1]
        base["packages"] = [{"registryType": "npm", "identifier": ident, "transport": {"type": "stdio"}}]
        base["pkg_ids"] = {"npm": ident}
    return base


def fixture():
    """Counts and copy from the Concept D mocks (snapshot 2026-12-03, 35,406 listed)."""
    pw = _srv(name="io.github.microsoft/playwright-mcp", title="Playwright MCP", slug="io-github-microsoft-playwright-mcp",
              description="Playwright Tools for MCP",
              blurb="Playwright Tools for MCP. Lets your AI app drive a real browser: open pages, read the accessibility tree, click, type and screenshot.",
              category="Browser Automation", version="0.0.86", npm_weekly=9303866,
              pkg="@playwright/mcp", repository="https://github.com/microsoft/playwright-mcp",
              github={"stars": 40396, "forks": 3526, "pushed_at": "2026-12-01T00:00:00Z", "license": "Apache-2.0", "fetched": "2026-12-02"},
              claude_code="claude mcp add --transport stdio playwright-mcp -- npx -y @playwright/mcp",
              no_auth=True)
    chrome = _srv(name="io.github.ChromeDevTools/chrome-devtools-mcp", title="Chrome DevTools MCP", slug="chrome-devtools",
                  description="MCP server for Chrome DevTools", category="Browser Automation", npm_weekly=2615295,
                  pkg="chrome-devtools-mcp", repository="https://github.com/ChromeDevTools/chrome-devtools-mcp",
                  no_auth=True, claude_code="claude mcp add --transport stdio chrome-devtools -- npx -y chrome-devtools-mcp@latest")
    pilot = _srv(name="io.github.gAI-ventures/pilotfish", title="pilotfish", slug="pilotfish",
                 description="Hosted browsers", category="Browser Automation", npm_weekly=0, transport="Local",
                 repository="https://github.com/gAI-ventures/pilotfish")
    cloud = _srv(name="com.microsoft/playwright-cloud-browsers", title="Playwright Cloud Browsers", slug="playwright-cloud",
                 description="Managed Playwright cloud browsers for scalable browser automation and AI agent workflows.",
                 category="Browser Automation", transport="Remote", npm_weekly=0, registries=["hosted"],
                 remotes=[{"type": "streamable-http", "url": "https://playwright.microsoft.com/mcp"}],
                 official=True, updated="2026-10-27")
    ctx = _srv(name="io.github.upstash/context7", title="Context7", slug="io-github-upstash-context7",
               description="Up-to-date docs for AI agents", category="Docs & Knowledge", transport="Remote",
               npm_weekly=1325440, registries=["hosted"],
               remotes=[{"type": "streamable-http", "url": "https://mcp.context7.com/mcp"}],
               claude_code="claude mcp add --transport http context7 https://mcp.context7.com/mcp",
               auth_badge="API key · optional")
    hits = [
        {"title": "Playwright MCP", "name": "io.github.microsoft/playwright-mcp", "slug": "io-github-microsoft-playwright-mcp",
         "description": "Playwright Tools for MCP", "category": "Browser Automation", "transport": "Local", "auth": "none", "official": True, "updated": "2026-11-18"},
        {"title": "Playwright Cloud Browsers", "name": "com.microsoft/playwright-cloud-browsers", "slug": "playwright-cloud",
         "description": "Managed Playwright cloud browsers for scalable browser automation and AI agent workflows.",
         "category": "Browser Automation", "transport": "Remote", "official": True, "updated": "2026-10-27"},
        {"title": "Endform", "name": "dev.endform/mcp", "slug": "endform",
         "description": "Find failing, flaky, and slow Playwright tests on Endform and keep your suite healthy as it grows.",
         "category": "Developer Tools", "transport": "Remote", "updated": "2026-11-26"},
        {"title": "k11 Playwright QA", "name": "io.github.K11-Software-Solutions/playwright-qa", "slug": "playwright-qa",
         "description": "User stories to verified Playwright tests, and self-healing locators with an audit trail.",
         "category": "Developer Tools", "transport": "Local", "updated": "2026-11-26"},
        {"title": "Squally", "name": "dev.squally/mcp", "slug": "squally",
         "description": "Query Playwright test analytics from AI assistants: flaky tests, failures, CI time lost to retries.",
         "category": "Developer Tools", "transport": "Local", "updated": "2026-11-25"},
        {"title": "Invisible Playwright MCP", "name": "io.github.oss-invisible/invisible-playwright-mcp", "slug": "invisible-playwright",
         "description": "AI browser agent: browses, clicks, types, and reads real web pages from plain-English instructions.",
         "category": "Browser Automation", "transport": "Local", "updated": "2026-11-24"},
    ]
    fallow = {"title": "Fallow", "name": "io.github.fallow-rs/fallow", "slug": "fallow",
              "description": "Codebase intelligence for TypeScript and JavaScript, exposed as structured MCP analysis tools.",
              "transport": "Local", "npm_weekly": 2770914, "npm_fetched": "2026-12-02", "category": "Developer Tools",
              "claude_code": "claude mcp add --transport stdio fallow -- npx -y fallow",
              "updated_at": "2026-11-18T00:00:00Z", "registries": ["npm"]}
    e2e = {"title": "E2e", "name": "io.github.e2e-inc/e2e", "slug": "e2e",
           "description": "Open live web and mobile app sessions from an e2e project to inspect the app and try locators.",
           "transport": "Local", "npm_weekly": 1426772, "npm_fetched": "2026-12-02", "category": "Developer Tools",
           "claude_code": "claude mcp add --transport stdio e2e -- npx -y e2e",
           "updated_at": "2026-11-18T00:00:00Z", "registries": ["npm"]}
    agent = _srv(name="io.github.callstack/agent-device", title="agent-device", slug="agent-device",
                 description="Open source device layer for AI agents: control mobile, web, TV, and desktop apps over MCP.",
                 category="Developer Tools", npm_weekly=1309411, npm_fetched="2026-12-02",
                 claude_code="claude mcp add --transport stdio agent-device -- npx -y agent-device")
    supabase = _srv(name="com.supabase/mcp", title="Supabase", slug="supabase", transport="Remote",
                    description="MCP server for interacting with the Supabase platform.",
                    keywords="PostgreSQL", category="Databases", npm_weekly=205961, auth_badge="OAuth",
                    claude_code="claude mcp add --transport http supabase https://mcp.supabase.com/mcp",
                    updated_at="2026-11-26T00:00:00Z")
    pg = _srv(name="io.github.antonorlov/mcp-postgres-server", title="PostgreSQL", slug="mcp-postgres",
              description="MCP server for PostgreSQL: local, Docker, RDS, Neon, Supabase, or behind an SSH bastion.",
              category="Databases", npm_weekly=1485, updated_at="2026-11-29T00:00:00Z",
              claude_code="claude mcp add --transport stdio mcp-postgres-server -- npx -y mcp-postgres-server")
    doctor = _srv(name="io.github.alaev-dev/pg-doctor", title="pg-doctor", slug="pg-doctor",
                  description="Read-only PostgreSQL diagnostics for AI agents: slow queries, plans, bloat, vacuum, locks, replicas.",
                  category="Databases", npm_weekly=900, updated_at="2026-12-02T18:00:00Z")
    leash = _srv(name="io.github.mufasil/pgleash", title="pgleash", slug="pgleash",
                 description="Postgres proxy for AI agents: read-only by default, blocks DROP and unbounded DELETE, caps rows.",
                 category="Security", npm_weekly=400, updated_at="2026-11-30T00:00:00Z")
    cubi = _srv(name="com.cubibase/mcp", title="CubiBase", slug="cubibase",
                description="Operate CubiBase PostgreSQL backends: projects, schema, rows, SQL, storage, functions, logs, docs.",
                category="Databases", npm_weekly=200, updated_at="2026-12-02T11:00:00Z", packages=[])
    fillers = [_srv(name=f"io.github.example/pg-extra-{i}", title=f"pg extra {i}", slug=f"pg-extra-{i}",
                    description="PostgreSQL helper", category="Databases", npm_weekly=0,
                    updated_at="2020-01-01T00:00:00Z", packages=[], registries=[]) for i in range(164)]
    servers = [pw, chrome, pilot, cloud, ctx, fallow, e2e, agent, supabase, pg, doctor, leash, cubi, *fillers]
    return {
        "generated_date": "2026-12-03", "generated_at": "2026-12-03T12:07:00+00:00",
        "registry_records": 83269, "server_count": 35406, "servers": servers, "extended": [],
        "deleted_count": 2178, "deprecated_count": 1210, "outside_window_count": 44475, "new_this_week": 10685,
        "categories": ["Browser Automation", "Docs & Knowledge"],
        "active_count": 35406, "remote_count": 24663, "local_count": 10605,
        "category_counts": {"Browser Automation": 328, "Docs & Knowledge": 770},
        "top": [pw, {
            "title": "Fallow", "name": "io.github.fallow-rs/fallow", "slug": "fallow",
            "description": "Codebase intelligence for TypeScript and JavaScript, exposed as structured MCP analysis tools.",
            "transport": "Local", "npm_weekly": 2770914, "npm_fetched": "2026-12-02",
            "claude_code": "claude mcp add --transport stdio fallow -- npx -y fallow",
        }, chrome, {
            "title": "E2e", "name": "io.github.e2e-inc/e2e", "slug": "e2e",
            "description": "Open live web and mobile app sessions from an e2e project to inspect the app and try locators.",
            "transport": "Local", "npm_weekly": 1426772, "npm_fetched": "2026-12-02",
            "claude_code": "claude mcp add --transport stdio e2e -- npx -y e2e",
        }, ctx],
        "query_layout": {"playwright": {"total": 38, "remote": 10, "local": 28, "recent": 24, "hits": hits}},
        "not_found_query": "postgres-mcp",
        "not_found_hits": [
            {"title": "PostgreSQL", "name": "io.github.antonorlov/mcp-postgres-server", "slug": "mcp-postgres",
             "description": "MCP server for PostgreSQL: local, Docker, RDS, Neon, Supabase, or behind an SSH bastion.",
             "category": "Databases", "transport": "Local", "updated": "2026-11-29"},
            {"title": "pg-doctor", "name": "io.github.alaev-dev/pg-doctor", "slug": "pg-doctor",
             "description": "Read-only PostgreSQL diagnostics for AI agents: slow queries, plans, bloat, vacuum, locks, replicas.",
             "category": "Databases", "transport": "Local", "updated": "2026-12-02"},
        ],
    }


def build(out):
    out = pathlib.Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in ("style.css", "site.js", "gl.js", "favicon.svg", "app.js"):
        shutil.copy(ROOT / name, out / name)
    shutil.copytree(ROOT / "fonts", out / "fonts")
    data = fixture()
    build_data.mark_index_tier(data["servers"] + (data.get("extended") or []))
    (out / "data.json").write_text(json.dumps(data))
    made, topic_map = hubs.topic_index(data["servers"], data.get("extended") or [])
    hubs.shell.set_hubs(s for s, _, _ in made)
    render(out, (ROOT / "index.source.html").read_text())
    (out / "llms.txt").write_text("# getmcpindex\n> Searchable index of the official MCP registry.\n")
    (out / "llms-full.txt").write_text("# getmcpindex: full\n## Playwright MCP\n")
    guides.write(out, data)
    hubs.write(out, data)
    hubs.write_topics(out, data)
    hubs.write_stats(out, data)
    intent_pages.write(out, data)
    ranking_pages.write(out, data)
    ai_page.write(out, data, [], 30, 120, 40)
    trust_pages.write(out, data, 30, 120, 40)
    (out / "404.html").write_text(hubs.not_found(data))
    report = state_report.compute(data, {"fixture-a": {"first_complete_capture": "2026-12-01T10:00:00+00:00"},
                                         "fixture-b": {"first_complete_capture": "2026-12-02T10:00:00+00:00"}})
    state_report.write(out, data, state_report.merge(None, report))
    badge_page.write(out, data)
    build_data.mark_index_tier(data["servers"])
    build_data.generate_details(data, str(out), topics=topic_map)
    return out


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/concept-d-site"))
