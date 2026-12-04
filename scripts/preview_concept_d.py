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
import trust_pages
from render_catalog import render

ROOT = pathlib.Path(__file__).resolve().parents[1]


def fixture():
    local = {
        "name": "io.github.microsoft/playwright-mcp", "title": "Playwright MCP",
        "slug": "io-github-microsoft-playwright-mcp", "description": "Playwright Tools for MCP",
        "category": "Browser Automation", "transport": "Local", "updated_at": "2026-11-18T00:00:00Z",
        "npm_weekly": 9303866, "npm_fetched": "2026-12-02", "registries": ["npm"], "version": "0.0.86",
        "packages": [{"registryType": "npm", "identifier": "@playwright/mcp", "transport": {"type": "stdio"}}],
        "pkg_ids": {"npm": "@playwright/mcp"}, "repository": "https://github.com/microsoft/playwright-mcp",
        "github": {"stars": 40396, "forks": 3526, "pushed_at": "2026-12-01T00:00:00Z", "license": "Apache-2.0", "fetched": "2026-12-02"},
        "claude_code": "claude mcp add --transport stdio playwright-mcp -- npx -y @playwright/mcp",
    }
    remote = {
        "name": "io.github.upstash/context7", "title": "Context7", "slug": "io-github-upstash-context7",
        "description": "Up-to-date docs for AI agents", "category": "Docs & Knowledge", "transport": "Remote",
        "updated_at": "2026-12-02T00:00:00Z", "npm_weekly": 1325440, "npm_fetched": "2026-12-02",
        "remotes": [{"type": "streamable-http", "url": "https://mcp.context7.com/mcp"}],
        "github": {"stars": 12000, "forks": 800, "pushed_at": "2026-12-02T00:00:00Z", "license": "MIT", "fetched": "2026-12-02"},
        "claude_code": "claude mcp add --transport http context7 https://mcp.context7.com/mcp",
    }
    pg = []
    for i in range(5):
        pg.append({
            "name": f"io.github.example/pg-{i}", "title": f"PostgreSQL {i}", "slug": f"pg-{i}",
            "description": "Query PostgreSQL databases with read-only SQL", "category": "Databases",
            "transport": "Local", "updated_at": "2026-12-01T00:00:00Z", "npm_weekly": 1485 - i,
            "packages": [{"registryType": "npm", "identifier": f"pg-{i}", "transport": {"type": "stdio"}}],
            "pkg_ids": {"npm": f"pg-{i}"},
        })
    servers = [local, remote] + pg
    return {
        "generated_date": "2026-12-04", "generated_at": "2026-12-04T03:00:36+00:00",
        "registry_records": 83269, "server_count": len(servers), "servers": servers, "extended": [],
        "deleted_count": 2178, "deprecated_count": 1210, "outside_window_count": 44475, "new_this_week": 10685,
        "category_counts": {"Browser Automation": 1, "Docs & Knowledge": 1, "Databases": 5},
        "top": [local, remote],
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
    (out / "data.json").write_text(json.dumps(data))
    render(out, (ROOT / "index.source.html").read_text())
    (out / "llms.txt").write_text("# getmcpindex\n> Searchable index of the official MCP registry.\n")
    (out / "llms-full.txt").write_text("# getmcpindex: full\n## Playwright MCP\n")
    guides.write(out, data)
    hubs.write(out, data)
    hubs.write_topics(out, data)
    hubs.write_stats(out, data)
    intent_pages.write(out, data)
    ai_page.write(out, data, [], 30, 120, 40)
    trust_pages.write(out, data, 30, 120, 40)
    (out / "404.html").write_text(hubs.not_found(data))
    build_data.mark_index_tier(data["servers"])
    build_data.generate_details(data, str(out))
    return out


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/concept-d-site"))
