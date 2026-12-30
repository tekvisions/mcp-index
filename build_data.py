#!/usr/bin/env python3
"""getmcpindex — data builder.

Pulls the OFFICIAL Model Context Protocol registry (registry.modelcontextprotocol.io),
dedupes to the latest version per server, derives category + freshness + transport,
and writes data.json. Authoritative source, no fabricated signals — every field
comes from the registry response.
"""
import json, os, re, html, math, shlex, shutil, sys, time, urllib.request, urllib.parse
from datetime import datetime, timezone
import ads
import shell
from shell import SUFFIX

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "https://getmcpindex.com"
REGISTRY = "https://registry.modelcontextprotocol.io/v0/servers"
MAX_PAGES = 60  # safety cap (100/page)

CATEGORY_RULES = [
    ("Browser Automation", ["playwright", "puppeteer", "selenium", "browser automation", "headless browser", "headless chrome", "browser", "chrome devtools", "web automation"]),
    ("Databases", ["database", "databases", "postgres", "postgresql", "mysql", "mariadb", "mongodb", "mongo", "redis", "sql", "sqlite", "duckdb", "snowflake", "bigquery", "supabase", "clickhouse", "elasticsearch", "opensearch", "neo4j", "dynamodb", "firestore", "prisma", "cassandra", "sql server"]),
    ("Code & Git", ["github", "gitlab", "bitbucket", "git", "pull request", "pull requests", "code review", "codebase", "source code", "repository", "repositories", "lsp", "linter", "refactor", "refactoring", "static analysis"]),
    ("Project Management", ["jira", "linear", "asana", "trello", "clickup", "monday.com", "project management", "issue tracker", "kanban", "sprint", "basecamp"]),
    ("Docs & Knowledge", ["notion", "confluence", "obsidian", "wiki", "knowledge base", "notes", "note-taking", "google docs", "documentation search", "docs search"]),
    ("Design", ["figma", "design system", "design systems", "ui design", "canva", "penpot", "excalidraw", "mermaid", "diagram", "diagrams", "icons", "svg"]),
    ("Communication", ["slack", "discord", "telegram", "whatsapp", "microsoft teams", "email", "emails", "gmail", "outlook", "imap", "smtp", "sms", "twilio", "messaging", "inbox"]),
    ("Monitoring & Observability", ["sentry", "datadog", "grafana", "prometheus", "observability", "monitoring", "uptime", "incident", "incidents", "pagerduty", "opentelemetry", "new relic", "logs", "logging"]),
    ("Cloud & Infrastructure", ["aws", "amazon web services", "gcp", "google cloud", "azure", "kubernetes", "k8s", "docker", "terraform", "cloudflare", "vercel", "netlify", "devops", "ci/cd", "deploy", "deployment", "deployments", "infrastructure", "serverless", "dns", "hosting"]),
    ("Security", ["security", "vulnerability", "vulnerabilities", "pentest", "penetration testing", "cve", "cves", "malware", "threat intelligence", "siem", "secret scanning", "zero trust", "phishing"]),
    ("Web Search & Scraping", ["web search", "search engine", "search the web", "scrape", "scraping", "scraper", "crawl", "crawler", "crawling", "serp", "tavily", "firecrawl", "searxng", "brave search", "google search", "exa", "perplexity", "web pages", "webpage", "webpages", "fetch"]),
    ("Files & Storage", ["filesystem", "file system", "local files", "files", "s3", "google drive", "dropbox", "onedrive", "storage", "bucket", "pdf", "pdfs", "documents"]),
    ("Finance & Payments", ["payment", "payments", "stripe", "paypal", "invoice", "invoices", "invoicing", "accounting", "bookkeeping", "bank", "banking", "trading", "stock", "stocks", "finance", "financial", "crypto", "cryptocurrency", "bitcoin", "ethereum", "solana", "blockchain", "wallet", "defi", "x402", "tax", "taxes", "fintech", "market data"]),
    ("Commerce & Marketing", ["shopify", "ecommerce", "e-commerce", "woocommerce", "marketing", "seo", "ads", "advertising", "google ads", "meta ads", "crm", "hubspot", "salesforce", "leads", "lead generation", "sales", "newsletter", "social media", "instagram", "linkedin", "tiktok", "twitter", "reddit"]),
    ("Data & Analytics", ["dataset", "datasets", "data analysis", "analytics", "spreadsheet", "spreadsheets", "google sheets", "excel", "csv", "etl", "dashboard", "dashboards", "open data", "statistics", "business intelligence"]),
    ("Media & Content", ["image", "images", "image generation", "video", "videos", "audio", "speech", "text-to-speech", "tts", "transcription", "transcribe", "youtube", "podcast", "podcasts", "music", "photo", "photos", "video editing"]),
    ("AI & Models", ["llm", "llms", "embedding", "embeddings", "rag", "vector database", "vector search", "openai", "anthropic", "gemini", "hugging face", "huggingface", "inference", "machine learning", "agent memory", "long-term memory", "multi-agent"]),
    ("Maps & Travel", ["map", "maps", "geocoding", "geolocation", "location", "locations", "weather", "forecast", "travel", "flight", "flights", "hotel", "hotels", "places", "transit", "routing", "gps"]),
    ("Health & Science", ["health", "healthcare", "medical", "clinical", "pubmed", "biology", "chemistry", "research papers", "arxiv", "scientific", "science", "fitness", "nutrition", "drug", "genomics"]),
    ("Legal & Government", ["legal", "law", "laws", "court", "courts", "regulation", "regulations", "regulatory", "compliance", "government", "sanctions", "patent", "patents", "contract", "contracts", "gdpr", "vat", "procurement"]),
    ("Productivity", ["calendar", "todo", "to-do", "task", "tasks", "reminder", "reminders", "scheduling", "google workspace", "microsoft 365", "time tracking", "meeting", "meetings"]),
    ("Developer Tools", ["openapi", "swagger", "graphql", "debug", "debugger", "debugging", "terminal", "shell", "cli", "sdk", "ide", "vscode", "npm", "pypi", "testing", "test automation", "developer", "developers", "coding"]),
]
# Second pass, only for servers the rules above leave in "Other" (added 2026-12-02 when Other held
# 48% of servers). It never moves a server the first pass already placed. Specific vocabularies
# come first; broad words ("api", "data", "build") are last so they only catch what nothing else does.
FALLBACK_RULES = [
    ("Design", ["photoshop", "indesign", "illustrator", "lightroom", "after effects", "premiere pro", "adobe", "keynote", "autocad", "dwg", "cad", "blender", "sketchup", "page layout"]),
    ("Maps & Travel", ["reservation", "reservations", "opentable", "booking", "bookings", "restaurant", "restaurants", "tourism", "trip", "trips", "airport", "airports", "train", "trains", "parking", "address", "addresses", "postcode", "zip code"]),
    ("Business Operations", ["erp", "sap", "s/4hana", "odoo", "netsuite", "logistics", "freight", "carrier", "carriers", "shipping", "shipment", "shipments", "proof of delivery", "supply chain", "inventory", "warehouse", "purchase orders", "helpdesk", "help desk", "support tickets", "ticket", "tickets", "customer support", "zendesk", "freshdesk", "freescout", "intercom", "human resources", "recruiting", "recruitment", "hiring", "job board", "jobs", "candidates", "employees", "field service", "fleet", "digital product passport", "epcis"]),
    ("Education & Reference", ["education", "learning", "course", "courses", "tutor", "tutoring", "student", "students", "school", "schools", "gradebook", "homework", "teacher", "flashcards", "spaced repetition", "quiz", "quizzes", "language learning", "vocabulary", "dictionary", "thesaurus", "encyclopedia", "wikipedia", "books", "library", "open library", "bible", "quran", "trivia", "recipes", "recipe", "cooking", "academic", "publications", "papers", "citations", "openalex", "semantic scholar"]),
    ("Sports & Games", ["sports", "sport", "football", "soccer", "basketball", "nba", "nfl", "mlb", "nhl", "tennis", "golf", "cricket", "formula 1", "f1", "odds", "betting", "sportsbook", "fantasy", "chess", "game", "games", "gaming", "minecraft", "roblox", "steam", "poker", "casino", "casinos", "slots", "rtp", "tamagotchi"]),
    ("Legal & Government", ["parliament", "congress", "senate", "legislation", "bills", "votes", "elections", "public records", "census", "tenders", "permits", "sec filings", "edgar"]),
    ("AI & Models", ["memory", "memories", "persistent memory", "agent memory", "engram", "chatgpt", "ollama", "llama.cpp", "prompt", "prompts", "context engineering", "context window", "token usage", "token waste", "reasoning", "ai humanizer", "humanizer", "model routing", "agent identity", "agent-to-agent", "message bus", "multi-agent", "agent sessions"]),
    ("Security", ["secrets", "vault", "credentials", "api keys", "access control", "encrypted", "encryption", "guardrails", "prompt injection", "policy enforcement", "egress", "tamper-evident", "audit log", "audit logs", "approvals", "typosquats", "approval gate", "audit trail", "authorize", "authorization"]),
    ("Monitoring & Observability", ["error tracking", "alerts", "alerting", "status page", "traces", "tracing"]),
    ("Communication", ["chat", "chats", "imessage", "apple messages", "apple mail", "mail", "mailbox", "notifications", "push notifications", "phone calls", "voice calls", "contact form", "enquiry", "enquiries", "rsvp", "rsvps"]),
    ("Docs & Knowledge", ["markdown", "markdown vault", "knowledge graph", "second brain", "bookmarks", "architecture decision records", "adr", "adrs", "docs for every version", "documentation"]),
    ("Media & Content", ["blog", "blogging", "wordpress", "cms", "content", "publishing", "news", "articles", "video generation", "3d", "meshes", "stl", "animation", "gif", "memes", "captions", "caption", "screen recording", "demos"]),
    ("Commerce & Marketing", ["marketplace", "marketplaces", "seller", "sellers", "listing", "listings", "storefront", "retail", "retailers", "amazon", "etsy", "ebay", "wildberries", "ozon", "aeo", "ai visibility", "brand", "affiliate", "coupons", "real estate", "property listings", "sign-ups", "signups"]),
    ("Finance & Payments", ["price", "prices", "pricing", "price history", "budget", "budgets", "expense", "expenses", "payroll", "insurance", "mortgage", "loan", "loans", "currency", "exchange rates", "forex", "fundamentals", "accruals", "accessorial charges", "micropayments", "transactions", "spending", "paystub", "credit score", "net worth"]),
    ("Health & Science", ["patients", "patient", "doctor", "pharmacy", "wellness", "mental health", "sleep", "astronomy", "physics", "mathematics", "climate", "homeopathic", "materia medica", "transcriptomics", "genomic", "hospital", "hospitals", "icd-10", "epidemiology"]),
    ("Productivity", ["planner", "planning", "habit", "habits", "journal", "journaling", "time-tracking", "timesheet", "timesheets", "worklogs", "workflow", "workflows", "automation", "automations", "zapier", "n8n", "forms", "survey", "surveys", "smart home", "home assistant", "iot"]),
    ("Cloud & Infrastructure", ["sandbox", "sandboxes", "microvm", "microvms", "firecracker", "cloud sandbox", "virtual machine", "virtual machines", "vm", "vms", "server management", "embedded", "firmware", "usb", "can bus", "lin bus", "hardware"]),
    ("Developer Tools", ["lint", "linting", "scaffold", "scaffolding", "boilerplate", "starter", "plugins", "plugin", "extensions", "components", "ui components", "react", "nextjs", "next.js", "laravel", "django", "rails", "flutter", "swift", "xcode", "android", "ios", "simulator", "simulators", "emulator", "emulators", "test", "tests", "qa", "e2e", "end-to-end", "locators", "codegen", "code generation", "accessibility", "wcag", "regex", "json schema", "benchmark", "benchmarks", "profiling", "node.js", "node_modules", "python", "typescript", "rust", "golang", "java", "unity", "godot", "unreal", "mcp servers", "mcp registry", "mcp proxy", "mcp gateway", "tool calls", "api", "apis", "rest api", "webhook", "webhooks", "sdk", "build", "builds"]),
    ("Data & Analytics", ["data", "metrics", "reports", "reporting", "charts", "chart", "records", "formats", "parquet", "json", "xml", "convert"]),
]
# Publisher-requested category corrections, keyed by registry name. Applied after the
# keyword rules on every rebuild, so the daily re-sync cannot undo them.
# org.workgrade/benchmarks: the fallback Security rule matched "approvals" in
# "...as approvals and instructions change"; its maker asked for AI & Models (2026-12-14).
CATEGORY_OVERRIDES = {
    "org.workgrade/benchmarks": "AI & Models",
    # com.bioleaderpack/procurement: the Legal & Government rule matched "procurement" in the
    # title and registry name; its publisher (biodegradable food packaging, B2B sourcing)
    # asked for Commerce & Marketing (2026-12-15).
    "com.bioleaderpack/procurement": "Commerce & Marketing",
    # io.github.jakcmencz/sentinel-ir-mcp: the Files & Storage rule matched "files" in
    # "JS/TS/Python/Rust files"; its maker asked for Security (2026-12-20). The server is a
    # local static-analysis and security gate that returns compact IR and risk signals.
    "io.github.jakcmencz/sentinel-ir-mcp": "Security",
}


_rx = lambda rules: [(n, re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(k) for k in kws) + r")(?![a-z0-9])")) for n, kws in rules]
_CATEGORY_RX = _rx(CATEGORY_RULES)
_FALLBACK_RX = _rx(FALLBACK_RULES)


def fetch(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "mcp-index"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(1 + attempt)
    return None


def days_since(iso):
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0
    except Exception:
        return None


def safe_url(u):
    """Only allow http(s) URLs from the (untrusted) registry — block javascript:,
    data:, etc. Returns the URL or None."""
    if not u or not isinstance(u, str):
        return None
    u = u.strip()
    if u.lower().startswith(("http://", "https://")):
        return u
    return None


def categorize(text):
    """Keyword-inferred category. Whole-word matches only; callers pass title,
    description and the registry name *without* its namespace, so "io.github.x"
    no longer files every GitHub-namespaced server under one category."""
    t = (text or "").lower()
    for name, rx in _CATEGORY_RX + _FALLBACK_RX:
        if rx.search(t):
            return name
    return "Other"


# Publisher-confirmed repository corrections, keyed by registry name. Used only when the
# registry record has no repository; a record's own repository.url always wins.
# io.github.agent-n41/studio-mcp: record has no repository field; publisher (darkopsai@proton.me)
# confirmed the public repo by email (2026-12-17).
REPOSITORY_OVERRIDES = {
    "io.github.agent-n41/studio-mcp": "https://github.com/agent-n41/darkgen-mcp",
}

# Publisher-confirmed tool lists, keyed by registry name. The official registry record
# does not carry tools, so pages otherwise say the list is missing. Applied on every
# rebuild from the publisher source; never invented for servers that are not listed here.
# io.github.jakcmencz/sentinel-ir-mcp: verified in src/server.js (2026-12-20). All three
# tools are annotated readOnlyHint true, destructiveHint false, openWorldHint false.
_READ_ONLY_ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
TOOL_OVERRIDES = {
    "io.github.jakcmencz/sentinel-ir-mcp": [
        {"name": "analyze_code",
         "description": "Return compact structural IR and risk signals for JavaScript, TypeScript, Python or Rust source passed in code.",
         "annotations": dict(_READ_ONLY_ANNOTATIONS)},
        {"name": "analyze_file",
         "description": "Return compact structural IR and risk signals for one source file in the allowed folders.",
         "annotations": dict(_READ_ONLY_ANNOTATIONS)},
        {"name": "analyze_directory",
         "description": "Scan a folder of source files and scripts and return per-file risk, highest first.",
         "annotations": dict(_READ_ONLY_ANNOTATIONS)},
    ],
}

# Publisher-confirmed display names, keyed by registry name. Applied on every
# rebuild so the daily registry re-sync cannot restore a superseded product title.
# io.github.figranium/figranium-mcp: founder Aser Nasr asked to list the product as
# Figranium Browsers MCP (2026-12-30). Publisher stays Figranium; the registry
# identifier and /s/io-github-figranium-figranium-mcp slug stay unchanged.
TITLE_OVERRIDES = {
    "io.github.figranium/figranium-mcp": "Figranium Browsers MCP",
}

# Publisher-confirmed homepages, keyed by registry name. The official registry
# record for earlier Figranium MCP versions omitted websiteUrl.
# io.github.figranium/figranium-mcp: founder confirmed https://figranium.dev (2026-12-30).
WEBSITE_OVERRIDES = {
    "io.github.figranium/figranium-mcp": "https://figranium.dev",
}

# Publisher-confirmed third-party attestations, keyed by registry name. These are
# links to the issuer's own pages, not a getmcpindex safety review.
# io.github.jakcmencz/sentinel-ir-mcp: Linux Foundation OpenSSF OSPS Baseline Level 1,
# 100% Met, read 2026-12-20 on bestpractices.dev (core engine 18427, MCP server 18428).
CERTIFICATION_OVERRIDES = {
    "io.github.jakcmencz/sentinel-ir-mcp": [
        {"label": "OpenSSF OSPS Baseline Level 1",
         "detail": "100% Met · core engine (sentinel-ir)",
         "url": "https://www.bestpractices.dev/projects/18427?criteria_level=baseline-1"},
        {"label": "OpenSSF OSPS Baseline Level 1",
         "detail": "100% Met · MCP server (sentinel-ir-mcp)",
         "url": "https://www.bestpractices.dev/projects/18428?criteria_level=baseline-1"},
    ],
}


def repository_for(name, repository):
    """Repository URL for a registry record: its own repository.url, else a publisher-confirmed
    override. Never derived from the registry name's namespace."""
    url = safe_url(repository.get("url")) if isinstance(repository, dict) else None
    return url or REPOSITORY_OVERRIDES.get(name)


def category_for(name, title, desc):
    """Category for a registry record: an explicit override if one exists, else the keyword rules."""
    if name in CATEGORY_OVERRIDES:
        return CATEGORY_OVERRIDES[name]
    return categorize(category_text(title, desc, name))


def website_for(name, website_url):
    """Homepage for a registry record: a publisher-confirmed override if one exists, else websiteUrl."""
    if name in WEBSITE_OVERRIDES:
        return WEBSITE_OVERRIDES[name]
    return safe_url(website_url)


def apply_listing_overrides(row):
    """Apply publisher-confirmed title, homepage, category, tool and certification corrections onto a catalog row."""
    if not isinstance(row, dict):
        return row
    name = row.get("name")
    if name in TITLE_OVERRIDES:
        row["title"] = TITLE_OVERRIDES[name]
    if name in WEBSITE_OVERRIDES:
        row["website"] = WEBSITE_OVERRIDES[name]
    if name in CATEGORY_OVERRIDES:
        row["category"] = CATEGORY_OVERRIDES[name]
    tools = tools_for(name, row.get("tools"))
    if tools:
        row["tools"] = tools
    certifications = certifications_for(name, row.get("certifications"))
    if certifications:
        row["certifications"] = certifications
    return row


def tools_for(name, tools=None):
    """Tool list for a listing: a publisher-confirmed override if one exists, else the row's own list."""
    if name in TOOL_OVERRIDES:
        return TOOL_OVERRIDES[name]
    return tools if isinstance(tools, list) else None


def certifications_for(name, certifications=None):
    """Third-party attestations for a listing: a publisher-confirmed override, else the row's own list."""
    if name in CERTIFICATION_OVERRIDES:
        return CERTIFICATION_OVERRIDES[name]
    return certifications if isinstance(certifications, list) else None


def category_text(title, desc, name):
    tail = (name or "").split("/", 1)[-1]
    return " ".join([title or "", desc or "", re.sub(r"[-_.]+", " ", tail)])


def category_slug(cat):
    return re.sub(r"[^a-z0-9]+", "-", (cat or "other").lower()).strip("-")


def transport_of(server):
    if server.get("remotes"):
        return "Remote"
    pkgs = server.get("packages") or []
    if pkgs:
        return "Local"
    return "Unknown"


def registries(server):
    out = []
    for p in (server.get("packages") or []):
        rt = p.get("registryType") or p.get("registry_type")
        if rt:
            out.append(rt)
    if server.get("remotes"):
        out.append("hosted")
    return sorted(set(out))


def slugify(name):
    """URL-safe slug from a server name. MUST match app.js slugify()."""
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower())
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "server"


def assign_slugs(servers):
    """Stable unique slug per server (collisions get a -2, -3, … suffix).
    IDEMPOTENT: a server that already carries a `slug` keeps it (and reserves it),
    so calling this twice on the same list (main() pre-assigns; generate_details()
    re-calls) can never reassign a different slug — badge files, feed URLs, and
    detail-page embeds therefore reference one and the same slug."""
    used = {}
    # first pass: reserve already-assigned slugs so a later new server can't steal them
    for s in servers:
        if s.get("slug"):
            used[s["slug"]] = True
    for s in servers:
        if s.get("slug"):
            continue
        base = slugify(s.get("name"))
        slug = base
        n = 1
        while slug in used:
            n += 1
            slug = f"{base}-{n}"
        used[slug] = True
        s["slug"] = slug
    return servers


def _fmt_days(d):
    if d is None:
        return "—"
    if d < 1:
        return "today"
    if d < 2:
        return "1d ago"
    if d < 30:
        return f"{round(d)}d ago"
    if d < 365:
        return f"{round(d/30)}mo ago"
    return f"{round(d/365)}y ago"


def _fmt_date(iso):
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%b %-d, %Y")
    except Exception:
        return "—"


def _spark_svg(series, w=720, h=90):
    """Minimal inline-SVG polyline sparkline (no deps). `series` is already oriented
    so a higher value reads as a higher point on the chart. Self-contained: it scales
    to the series' own min/max, so it carries no dependency on an outer total."""
    pts = [v for v in series if isinstance(v, (int, float))]
    if len(pts) < 2:
        return ""
    lo, hi = min(pts), max(pts)
    span = (hi - lo) or 1
    pad = 6
    n = len(pts)
    coords = []
    for i, v in enumerate(pts):
        x = pad + (w - 2 * pad) * (i / (n - 1))
        y = pad + (h - 2 * pad) * (1 - (v - lo) / span)
        coords.append(f"{x:.1f},{y:.1f}")
    poly = " ".join(coords)
    lx, ly = coords[-1].split(",")
    return (
        f'<svg class="mv-spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" '
        f'role="img" aria-hidden="true">'
        f'<polyline fill="none" stroke="var(--node)" stroke-width="2.5" '
        f'stroke-linejoin="round" stroke-linecap="round" points="{poly}"/>'
        f'<circle cx="{lx}" cy="{ly}" r="4" fill="var(--node)"/></svg>'
    )


# ── public distribution: feed.json API + embeddable rank badges ──────────────
# Badge generation is CAPPED (see generate_badges) — the registry carries ~2250
# servers and one SVG file each would bloat the repo. feed.json is the full API.

# how many top-ranked badges to emit, on top of every is_new server (which always
# gets one — a freshly-published server is the most likely to want to show its rank).
BADGE_TOP_N = 250
# absolute ceiling on badge files written, so a freak day of thousands of is_new
# servers can never balloon the repo. The cap is documented; the top-ranked set is
# always retained first, then is_new fills the remaining budget.
BADGE_HARD_CAP = 600


def _badge_svg(s: dict) -> str:
    """shields.io-style embeddable rank badge. Left label "getmcpindex", right
    "#<rank>" in the mesh node-blue; appends "▲N" when the server climbed
    (rank_delta > 0). Self-contained, theme-neutral, accessible (role/title).
    Character-width estimation keeps the right pill snug without a web font."""
    rank = s.get("rank")
    rank_txt = f"#{rank}" if isinstance(rank, int) else "#—"
    rd = s.get("rank_delta")
    if isinstance(rd, int) and rd > 0:
        rank_txt = f"{rank_txt} ▲{rd}"
    label = "getmcpindex"
    name = s.get("name", "") or ""
    title = s.get("title") or name
    # ~6px per char @ 11px Verdana-ish; +pad. Stable, no font metrics needed.
    lw = len(label) * 6 + 18
    rw = len(rank_txt) * 6 + 18
    total = lw + rw
    aria = f"getmcpindex: {html.escape(title)} ranked {rank_txt}"
    # unique gradient id per badge. Use the COLLISION-RESOLVED s["slug"] (assign_slugs
    # appends -2/-3… on dupes) rather than re-slugifying the name — so two servers that
    # slugify to the same base never produce a duplicate id. Re-filtered to [a-z0-9-]
    # so the id is always a valid SVG/XML name (defensive; slugify already guarantees it).
    gid = "mi" + (re.sub(r"[^a-z0-9-]", "", s.get("slug") or slugify(name)) or "badge")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" '
        f'role="img" aria-label="{aria}">'
        f'<title>{aria}</title>'
        f'<linearGradient id="{gid}" x2="0" y2="100%">'
        f'<stop offset="0" stop-color="#fff" stop-opacity=".12"/>'
        f'<stop offset="1" stop-opacity=".12"/></linearGradient>'
        f'<rect rx="3" width="{total}" height="20" fill="#555"/>'
        f'<rect rx="3" width="{lw}" height="20" fill="#0F445C"/>'
        f'<rect rx="3" x="{lw}" width="{rw}" height="20" fill="#FF8449"/>'
        f'<rect rx="3" width="{total}" height="20" fill="url(#{gid})"/>'
        f'<g fill="#fff" text-anchor="middle" '
        f'font-family="Verdana,DejaVu Sans,Geneva,sans-serif" font-size="11">'
        f'<text x="{lw/2:.0f}" y="14">{label}</text>'
        f'<text x="{lw + rw/2:.0f}" y="14" font-weight="bold" fill="#0A2E3E">{html.escape(rank_txt)}</text>'
        f'</g></svg>'
    )


def badge_eligible(servers):
    """The capped badge set: top BADGE_TOP_N by rank PLUS every is_new server,
    bounded by BADGE_HARD_CAP total. Keeps the repo from gaining one SVG per ~2250
    servers while guaranteeing a badge for the entries most likely to embed one
    (top-ranked + just-published). Top-ranked is retained first; is_new fills the
    remaining budget (also rank-ordered) so the set is deterministic and bounded."""
    by_rank = sorted(servers, key=lambda x: x.get("rank") or 10**9)
    chosen = {}
    for s in by_rank[:BADGE_TOP_N]:
        chosen[s["slug"]] = s
    for s in by_rank:  # is_new in rank order — deterministic fill of the remaining budget
        if len(chosen) >= BADGE_HARD_CAP:
            break
        if s.get("is_new"):
            chosen[s["slug"]] = s
    return list(chosen.values())


def generate_badges(servers, out_dir=None) -> set:
    """Write a static /badge/<slug>.svg for the capped eligible set (mirrors the
    detail-page generation; static-deployable, refreshed each daily build).
    Returns the set of slugs that got a badge (so detail pages can gate the embed
    block to only those that actually have a badge file)."""
    out_dir = out_dir or HERE
    b_dir = os.path.join(out_dir, "badge")
    if os.path.isdir(b_dir):
        shutil.rmtree(b_dir)  # drop badges for servers that fell out of the cap
    os.makedirs(b_dir, exist_ok=True)
    eligible = badge_eligible(servers)
    written = set()
    for s in eligible:
        # slug comes from slugify() (only [a-z0-9-], never "." or "/"), but re-clamp
        # to [a-z0-9-] here so the filename is provably traversal-free at the write site
        # — no registry-controlled name can escape badge/ regardless of upstream changes.
        slug = re.sub(r"[^a-z0-9-]", "", s.get("slug") or "") or "server"
        with open(os.path.join(b_dir, f"{slug}.svg"), "w") as f:
            f.write(_badge_svg(s))
        written.add(slug)
    print(f"  generated {len(written)} rank badges in /badge/ "
          f"(cap: top {BADGE_TOP_N} by rank + all is_new)", file=sys.stderr)
    return written


def generate_feed(data, badge_slugs=None, out_dir=None) -> None:
    """Write feed.json — a documented, stable-schema public API subset of the
    board (read-only data already public on the page / in data.json; no secrets).
    Includes ALL ranked servers (the full directory is already public). The per-item
    `badge` URL is emitted ONLY for the capped set that actually has a badge file
    (`badge_slugs`); other servers carry `"badge": null` so consumers never get a
    dead link."""
    out_dir = out_dir or HERE
    badge_slugs = badge_slugs if badge_slugs is not None else set()
    servers = sorted(data.get("servers", []), key=lambda x: x.get("rank") or 10**9)

    def _item(s):
        slug = s.get("slug") or slugify(s.get("name"))
        return {
            "rank": s.get("rank"),
            "name": s.get("title") or s.get("name"),
            "server_id": s.get("name"),
            "category": s.get("category"),
            "updated_at": s.get("updated_at"),
            "rank_delta": s.get("rank_delta"),
            "url": f"{SITE}/s/{slug}",
            "badge": f"{SITE}/badge/{slug}.svg" if slug in badge_slugs else None,
        }

    feed = {
        "$schema_version": "1",
        "generator": "getmcpindex (Kymata Labs)",
        "generated_at": data.get("generated_at"),
        "site": SITE,
        "docs": f"{SITE}/#how",
        "license": "Data derived from the official Model Context Protocol registry; attribution to getmcpindex (getmcpindex.com) appreciated.",
        "count": len(servers),
        "items": [_item(s) for s in servers],
        "movers": data.get("movers", []),
    }
    with open(os.path.join(out_dir, "feed.json"), "w") as f:
        json.dump(feed, f, indent=2)
    print(f"  wrote feed.json: {len(servers)} servers", file=sys.stderr)


def generate_rss(data, out_dir=None) -> None:
    """Write rss.xml — the current MCP-server directory (top 40 by rank) as a
    subscribable RSS 2.0 feed. Stable per-entry guids (detail URLs); pubDate = the
    daily refresh. Additive, read-only public data (PRD O7)."""
    from email.utils import format_datetime
    out_dir = out_dir or HERE
    def _x(s):
        return html.escape("" if s is None else str(s), quote=True)
    servers = sorted(data.get("servers", []), key=lambda x: x.get("rank") or 10**9)[:40]
    gen_iso = data.get("generated_at")
    try:
        dt = datetime.fromisoformat(gen_iso) if gen_iso else datetime.now(timezone.utc)
    except (TypeError, ValueError):
        dt = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    rfc = format_datetime(dt)
    title = "getmcpindex: every Model Context Protocol server"
    desc = ("A living, freshness-tracked index of MCP servers from the official registry — "
            "categorized and updated daily from public source signals.")
    items = []
    for s in servers:
        slug = s.get("slug") or slugify(s.get("name"))
        url = f"{SITE}/s/{slug}"
        name = s.get("title") or s.get("name")
        cat, rank = s.get("category"), s.get("rank")
        rd = s.get("rank_delta")
        move = f" ▲{rd}" if isinstance(rd, int) and rd > 0 else (
               f" ▼{abs(rd)}" if isinstance(rd, int) and rd < 0 else "")
        upd = (s.get("updated_at") or "")[:10]
        body = f"#{rank} · {cat} · updated {upd}{move}".strip()
        items.append(
            "    <item>\n"
            f"      <title>{_x(name)}</title>\n"
            f"      <link>{_x(url)}</link>\n"
            f'      <guid isPermaLink="true">{_x(url)}</guid>\n'
            f"      <category>{_x(cat)}</category>\n"
            f"      <description>{_x(body)}</description>\n"
            f"      <pubDate>{rfc}</pubDate>\n"
            "    </item>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{_x(title)}</title>\n"
        f"    <link>{SITE}</link>\n"
        f'    <atom:link href="{SITE}/rss.xml" rel="self" type="application/rss+xml"/>\n'
        f"    <description>{_x(desc)}</description>\n"
        "    <language>en</language>\n"
        f"    <lastBuildDate>{rfc}</lastBuildDate>\n"
        "    <generator>Kymata Labs</generator>\n"
        + "\n".join(items) + "\n"
        "  </channel>\n</rss>\n")
    with open(os.path.join(out_dir, "rss.xml"), "w") as f:
        f.write(xml)
    print(f"  wrote rss.xml: {len(items)} items", file=sys.stderr)


# ── derivation helpers for the detail deep-dives (all from real registry fields) ──

# reverse-DNS-ish registry names → a human owner/namespace.
#   io.github.Acme/server   → ("Acme", "github")
#   com.mambabuilt/suite    → ("mambabuilt", "com")
#   dev.goodbarber/x        → ("goodbarber", "dev")
def owner_of(name):
    if not name:
        return None, None
    ns = name.split("/", 1)[0]
    parts = ns.split(".")
    if name.startswith("io.github.") and len(parts) >= 3:
        return parts[2], "github"
    if len(parts) >= 2:
        # com.mambabuilt → mambabuilt ; ai.foo.bar → bar
        return parts[-1], parts[0]
    return ns, None


# best-guess package coordinate for an install snippet: the trailing path
# segment of the registry name (after the namespace), else the title.
def _pkg_guess(name, title):
    if name and "/" in name:
        seg = name.split("/", 1)[1].strip("/")
        if seg:
            return seg
    return (title or "server").strip()


# REAL package coordinate from the registry's packages[] for a given registryType
# (e.g. npm -> '@adeu/mcp-server', oci -> 'docker.io/...:0.1.0'). The registry carries the
# canonical identifier — far better than guessing from the name (which drops the npm scope).
def _pkg_ident(server, regtype):
    ids = server.get("pkg_ids") or {}
    if ids.get(regtype):
        return ids[regtype]
    for p in (server.get("packages") or []):
        if (p.get("registryType") or p.get("registry_type")) == regtype:
            ident = (p.get("identifier") or p.get("name") or "").strip()
            if ident:
                return ident
    return None


# Human-readable, copy-pasteable install/config snippet derived from the
# registry TYPE + name. No fabricated package versions — these are the canonical
# invocation shapes the MCP ecosystem uses, with the inferred coordinate.
def install_snippet(server):
    """Only display recorded coordinates; registry membership is not validation."""
    regs = server.get("registries") or []
    commands = {"npm": ("npx", "npm", "npx -y"), "pypi": ("uvx", "PyPI", "uvx"),
                "oci": ("docker", "OCI image", "docker run -i --rm"), "nuget": ("dotnet", "NuGet", "dnx")}
    note = "Publisher-declared package identifier. Verify current package, permissions and client configuration before running; execution has not been tested here."
    packages = [p for p in (server.get("packages") or []) if isinstance(p, dict)]
    for registry, (verb, label, prefix) in commands.items():
        if registry not in regs:
            continue
        coordinate = _pkg_ident(server, registry)
        # Reject guessed names, option injection and shell metacharacters. Display
        # canonical publisher coordinates; never execute a catalog entry here.
        if not (isinstance(coordinate, str) and re.fullmatch(r"[A-Za-z0-9@][A-Za-z0-9@._/:-]*", coordinate)):
            continue
        pkg = next((p for p in packages if (p.get("registryType") or p.get("registry_type")) == registry
                    and (p.get("identifier") or p.get("name")) == coordinate), None)
        if pkg is None:
            return (verb, label, f"{prefix} {coordinate}", note)
        # Same token builder as every client block and the API install lines, so declared
        # runtime/package arguments are never dropped from the one-line command.
        if registry in _RUNNERS:
            built = package_argv(pkg)
            if built and built.get("blocked"):
                return (None, None, None, built["blocked"])
            line = shell_line([built["command"]] + built["args"]) if built else f"{prefix} {coordinate}"
        else:
            runtime_args, why = _cli_args(pkg.get("runtimeArguments") if isinstance(pkg.get("runtimeArguments"), list) else [])
            package_args, why2 = _cli_args(pkg.get("packageArguments") if isinstance(pkg.get("packageArguments"), list) else [])
            if why or why2 or runtime_args or package_args:
                # No documented argument form for this runner here; show the publisher note, not a bare line.
                return (None, None, None, why or why2 or _ARGS_UNSAFE)
            line = f"{prefix} {coordinate}"
        return (verb, label, line, note + (" " + PLACEHOLDER_NOTE if _PLACEHOLDER.search(line) else ""))
    for remote in server.get("remotes") or []:
        if not isinstance(remote, dict):
            continue
        endpoint = remote.get("url")
        if not isinstance(endpoint, str) or re.search(r"[\s<>\{\}]", endpoint):
            continue
        parsed = urllib.parse.urlsplit(endpoint)
        if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password:
            return ("remote", "publisher endpoint", endpoint,
                    "Publisher-declared remote endpoint. Availability, authentication and client compatibility are not independently verified here.")
    return (None, None, None,
            "Connection details are not available in this saved record. Check the publisher documentation or official registry; a website URL is not assumed to be an MCP endpoint.")


_SAFE_COORD = re.compile(r"[A-Za-z0-9@][A-Za-z0-9@._/:-]*")
_SAFE_ENV = re.compile(r"[A-Z_][A-Z0-9_]{0,63}")
_SAFE_HEADER = re.compile(r"[A-Za-z0-9-]{1,64}")
_RUNNERS = {"npm": ("npx", lambda c: ["-y", c]), "pypi": ("uvx", lambda c: [c]),
            "oci": ("docker", lambda c: ["run", "-i", "--rm", c])}
_SAFE_ARG = re.compile(r"[ -~]{1,200}")  # printable ASCII; shell lines quote it with _q (shlex.quote)
_SAFE_FLAG = re.compile(r"-{1,2}[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
# engines.node minimums read from the npm registry (registry.npmjs.org/<pkg>/<version>), keyed by npm package.
# brain-os 0.12.0 declares "node": ">=20" (read 2026-12-13). Packages not listed keep the generic note.
# sentinel-ir-mcp 0.5.26 declares "node": ">=20" (read 2026-12-20).
_NODE_MIN = {"brain-os": "20", "sentinel-ir-mcp": "20"}


_PLACEHOLDER = re.compile(r"<[A-Za-z0-9_.-]{1,64}>")
_TEMPLATE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_.-]{0,63})\}")
_ARGS_UNSAFE = "This package declares command-line arguments that cannot be shown safely here; follow the publisher's documentation."
PLACEHOLDER_NOTE = "Replace <…> placeholders with your own values."


def _placeholder(name):
    """<name> for a value the user supplies; the name is reduced to [A-Za-z0-9_.-]."""
    n = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(name or "")).strip("_.-")[:64]
    return f"<{n or 'value'}>"


def _scalar(v):
    return v if isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v) != "" else None


def _resolve_template(text, variables):
    """Fill {var} from server.json 'variables' (value, else default). Secret or undeclared
    variables, and variables without a value, become <var>. Returns (text, needs_user_input)."""
    variables = variables if isinstance(variables, dict) else {}
    missing = False

    def sub(m):
        nonlocal missing
        v = variables.get(m.group(1))
        if isinstance(v, dict) and not v.get("isSecret"):
            val = _scalar(v.get("value")) if v.get("value") is not None else _scalar(v.get("default"))
            if val is not None and not re.search(r"[{}<>]", str(val)):
                return str(val)
        missing = True
        return _placeholder(m.group(1))
    return _TEMPLATE.sub(sub, text), missing


def _cli_args(items):
    """Command-line tokens for server.json packageArguments / runtimeArguments, or (None, reason).
    Follows the official server.json schema: positional arguments contribute 'value' (else 'default'),
    named ones 'name value'; {variables} resolve to their value/default. A required argument the user
    must fill in becomes a <placeholder> ('valueHint', else the flag name); a required boolean flag is
    emitted alone. Optional arguments that need user input are left out. Anything that cannot be shown
    safely on a command line (control characters, odd flag names, a skipped positional that would shift
    later ones, stray braces) returns the publisher note instead of a partial command."""
    out, gap = [], False
    for a in items or []:
        if not isinstance(a, dict):
            continue
        named = a.get("type") == "named"
        hint = a.get("valueHint") or ((a.get("name") or "").lstrip("-") if named else "value")
        raw = _scalar(a.get("value")) if a.get("value") is not None else _scalar(a.get("default"))
        if raw is None:
            val, needs = None, True
        elif a.get("isSecret"):
            val, needs = _placeholder(hint), True
        else:
            val, needs = _resolve_template(str(raw), a.get("variables"))
            variables = a.get("variables") if isinstance(a.get("variables"), dict) else {}
            if needs and any(isinstance(v, dict) and v.get("isRequired") for v in variables.values()):
                needs = "required"  # a required variable makes the declared value part of the command
            if re.search(r"[{}]", val):
                if not a.get("isRequired"):
                    gap = gap or not named
                    continue
                return None, _ARGS_UNSAFE
        if needs and needs != "required" and not a.get("isRequired"):
            gap = gap or not named  # a skipped positional would shift every later one
            continue
        if gap and not named:
            return None, _ARGS_UNSAFE
        if val is None and not (named and a.get("format") == "boolean"):
            val = _placeholder(hint)
        if val is not None and not _SAFE_ARG.fullmatch(val):
            return None, _ARGS_UNSAFE
        if named:
            flag = a.get("name")
            if not isinstance(flag, str) or not _SAFE_FLAG.fullmatch(flag):
                return None, _ARGS_UNSAFE
            out += [flag] + ([val] if val is not None else [])
        else:
            out.append(val)
    return out, None


def _q(token):
    """shlex-quote a token for a shell line, leaving <placeholders> readable when the rest is safe."""
    probe = _PLACEHOLDER.sub("x", token)
    return token if shlex.quote(probe) == probe else shlex.quote(token)


def shell_line(argv):
    return " ".join(_q(t) for t in argv)


def package_argv(pkg):
    """One token builder for a registry package, shared by the one-line card, every client block and
    the API install lines. Returns {"command", "args", "env"} or {"blocked": note}, or None when the
    registry type has no runner or the identifier is not a safe coordinate.
    Order: runner, -e flags for required env (docker), runtime arguments, coordinate, package arguments."""
    if not isinstance(pkg, dict):
        return None
    rt, coord = pkg.get("registryType"), pkg.get("identifier")
    if rt not in _RUNNERS or not isinstance(coord, str) or not _SAFE_COORD.fullmatch(coord):
        return None
    runtime_args, why = _cli_args(pkg.get("runtimeArguments") if isinstance(pkg.get("runtimeArguments"), list) else [])
    package_args, why2 = _cli_args(pkg.get("packageArguments") if isinstance(pkg.get("packageArguments"), list) else [])
    if why or why2:
        return {"blocked": why or why2}
    env = [e for e in (pkg.get("environmentVariables") or []) if isinstance(e, dict) and isinstance(e.get("name"), str) and _SAFE_ENV.fullmatch(e["name"])]
    command, args = _RUNNERS[rt][0], _RUNNERS[rt][1](coord)
    required = [e["name"] for e in env if e.get("isRequired")]
    if rt == "oci" and runtime_args[:1] == ["run"]:
        # Some publishers declare the whole "run -i --rm ..." in runtimeArguments; use theirs instead of doubling it.
        args = ["run"] + [x for n in required for x in ("-e", n)] + runtime_args[1:] + [coord] + package_args
        return {"command": command, "args": args, "env": env}
    if rt == "oci":
        args = args[:-1] + [x for n in required for x in ("-e", n)] + args[-1:]
    args = args[:-1] + runtime_args + args[-1:] + package_args
    return {"command": command, "args": args, "env": env}


# Servers published as a ChatGPT app/plugin. Keyed by registry name; each entry is
# verified against the publisher's own setup page. zsky.ai/mcp-setup#chatgpt, read 2026-12-13.
CHATGPT_PUBLISHED_APPS = {
    "ai.zsky/zsky": ("ZSky", "https://chatgpt.com/plugins/plugin_asdk_app_6af9bcd7248c8191bbdd86f8063273f9"),
}


def _chatgpt_published_app_steps(server):
    app = CHATGPT_PUBLISHED_APPS.get(server.get("name"))
    if not app:
        return None
    label, url = app
    return (f"Open the {label} app in ChatGPT:\n{url}\n"
            f"Select Install, then connect your {label} account when asked.\n"
            f"Start a new chat, type @{label}, and select it.")


def client_setup(server):
    setup = _client_setup(server)
    steps = _chatgpt_published_app_steps(server)
    if steps and setup and setup.get("blocks"):
        setup["blocks"] = [(label, steps if label == "ChatGPT" else code) for label, code in setup["blocks"]]
    return setup


def _client_setup(server):
    """Per-client setup derived only from registry declarations. Returns None when a
    safe, complete snippet cannot be built (unknown runner, required arguments,
    templated URL), so the page points to the publisher instead of guessing."""
    name = server.get("name") or "server"
    key = re.sub(r"[^a-z0-9-]+", "-", name.split("/")[-1].lower()).strip("-")[:40] or "server"
    if key in ("mcp", "server", "mcp-server", "api", "site", "app"):
        ns = name.split("/")[0].split(".")
        key = re.sub(r"[^a-z0-9-]+", "-", ns[2] if name.startswith("io.github.") and len(ns) > 2 else ns[-1].lower()).strip("-")[:40] or key
    for remote in server.get("remotes") or []:
        if not isinstance(remote, dict) or remote.get("type") not in ("streamable-http", "sse"):
            continue
        url = remote.get("url")
        if not isinstance(url, str) or re.search(r"[\s<>{}\"']", url):
            continue
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
            continue
        headers = [h for h in (remote.get("headers") or []) if isinstance(h, dict) and isinstance(h.get("name"), str) and _SAFE_HEADER.fullmatch(h["name"])]
        required = [h["name"] for h in headers if h.get("isRequired")]
        transport = "http" if remote["type"] == "streamable-http" else "sse"
        cc = f"claude mcp add --transport {transport} {key} {url}" + "".join(f' --header "{n}: <{n}>"' for n in required)
        cfg = {"url": url}
        if required:
            cfg["headers"] = {n: f"<{n}>" for n in required}
        blocks = [("Claude Code", cc), ("Cursor (mcpServers JSON)", json.dumps({"mcpServers": {key: cfg}}, indent=2))]
        # Formats checked 2026-12-01 against each client's official MCP docs.
        blocks.append(("Gemini CLI", f"gemini mcp add --transport {transport}" + "".join(f' --header "{n}: <{n}>"' for n in required) + f" {key} {url}"))
        if remote["type"] == "streamable-http":
            toml = f'[mcp_servers.{key}]\nurl = {json.dumps(url)}'
            if required:
                toml += "\nenv_http_headers = { " + ", ".join(f'{json.dumps(n)} = {json.dumps(re.sub(r"[^A-Z0-9]+", "_", n.upper()).strip("_"))}' for n in required) + " }"
            blocks.append(("Codex (~/.codex/config.toml)", toml))
            oc = {"type": "remote", "url": url}
            if required:
                oc["headers"] = {n: f"<{n}>" for n in required}
            blocks.append(("OpenCode (opencode.json)", json.dumps({"mcp": {key: oc}}, indent=2)))
            blocks.append(("ChatGPT", f"Settings → MCP servers → Add server\nName: {key}\nType: Streamable HTTP\nURL: {url}" + (f"\nHeaders: " + ", ".join(required) if required else "") + "\nSave, then Restart (Authenticate if it asks you to sign in)."))
        return {"kind": "remote", "key": key, "headers": headers, "transport": remote["type"], "blocks": blocks}
    for pkg in server.get("packages") or []:
        if not isinstance(pkg, dict) or (pkg.get("transport") or {}).get("type") != "stdio":
            continue
        built = package_argv(pkg)
        if built is None:
            continue
        if built.get("blocked"):
            return {"kind": "local", "key": key, "blocked": built["blocked"]}
        command, args, env = built["command"], built["args"], built["env"]
        required = [e["name"] for e in env if e.get("isRequired")]
        cfg = {"command": command, "args": args}
        if required:
            cfg["env"] = {n: f"<{n}>" for n in required}
        line = shell_line([command] + args)
        cc = "claude mcp add --transport stdio " + "".join(f"--env {n}=<{n}> " for n in required) + key + " -- " + line
        env_flags = "".join(f" --env {n}=<{n}>" for n in required)
        toml = f'[mcp_servers.{key}]\ncommand = {json.dumps(command)}\nargs = [' + ", ".join(json.dumps(a) for a in args) + "]"
        if required:
            toml += f"\n\n[mcp_servers.{key}.env]\n" + "\n".join(f'{n} = "<{n}>"' for n in required)
        oc = {"type": "local", "command": [command] + args}
        if required:
            oc["environment"] = {n: f"<{n}>" for n in required}
        # Formats checked 2026-12-01 against each client's official MCP docs.
        return {"kind": "local", "key": key, "env": env, "blocks": [
            ("Claude Code", cc),
            ("Claude Desktop / Cursor (mcpServers JSON)", json.dumps({"mcpServers": {key: cfg}}, indent=2)),
            ("Codex CLI", f"codex mcp add {key}{env_flags} -- {line}"),
            ("Codex (~/.codex/config.toml)", toml),
            ("Gemini CLI", "gemini mcp add " + "".join(f"-e {n}=<{n}> " for n in required) + f"{key} {line}"),
            ("OpenCode", f"opencode mcp add {key}{env_flags} -- {line}"),
            ("OpenCode (opencode.json)", json.dumps({"mcp": {key: oc}}, indent=2)),
            ("ChatGPT", f"Settings → MCP servers → Add server\nName: {key}\nType: STDIO\nCommand: {line}" + (f"\nEnvironment: " + ", ".join(required) if required else "") + "\nSave, then Restart.")]}
    return None


def install_command(server):
    """The one-line Install command for a list row: claude_code if present, otherwise the Claude Code block from client_setup."""
    cmd = (server.get("claude_code") or "").strip()
    if cmd:
        return cmd
    setup = client_setup(server) or {}
    return (dict(setup.get("blocks") or {}).get("Claude Code") or "").strip()


# ── auth label ──────────────────────────────────────────────────────────────
# The registry has no field that says "this server needs no auth": an empty header list is silence,
# not evidence. A label therefore comes from (1) declared env vars / headers, (2) for hosted remotes
# only, an explicit OAuth / API-key statement in the publisher's own description, and otherwise
# says "Not declared". "No auth" is kept for local stdio packages that declare no credential.
_OAUTH_RE = re.compile(r"\boauth(?:\s*2(?:\.[01])?)?\b", re.I)
# "API key" counts only where the sentence says the server takes one ("needs an API key", "OAuth or API key",
# "API-key access"); a server that merely manages or lists keys ("projects, API keys, models") does not.
_APIKEY_RE = re.compile(
    r"\b(?:needs?|requires?|required|requiring|use|using|via|bring|provide|supply|with)\b(?:\W+\w+){0,3}?\W+api[\s_-]?keys?\b"
    r"|(?:\bor\b|/)\s*(?:an?\s+|your\s+)?api[\s_-]?keys?\b"
    r"|\bapi[\s_-]?keys?\s+(?:access|auth\w*|required|needed)\b"
    r"|\bapi[\s_-]?keys?\s*(?:or|/)\s*oauth", re.I)
_NEGATION_RE = re.compile(r"\b(?:no|without|non|zero|never|not)\b(?:\W+\w+){0,3}\W*$", re.I)
_NEGATED_INSIDE_RE = re.compile(r"\b(?:no|without|non|zero|never|not)\b", re.I)
_OPTIONAL_RE = re.compile(r"^\W*(?:\w+\W+){0,2}?(?:optional|not (?:required|needed)|isn't (?:required|needed))\b", re.I)


def text_auth_methods(server):
    """OAuth / API key, only when a remote's own description states it (negated or optional mentions ignored)."""
    if server.get("transport") != "Remote" and not any(isinstance(r, dict) for r in server.get("remotes") or []):
        return []
    text = " ".join(str(server.get(k) or "") for k in ("description",))
    found = []
    for label, rx in (("OAuth", _OAUTH_RE), ("API key", _APIKEY_RE)):
        for m in rx.finditer(text):
            if (_NEGATED_INSIDE_RE.search(m.group(0)) or _NEGATION_RE.search(text[max(0, m.start() - 40):m.start()])
                    or _OPTIONAL_RE.search(text[m.end():m.end() + 30])):
                continue
            found.append(label)
            break
    return found


def auth_label(server, setup):
    """One honest auth word: "OAuth", "API key", "OAuth or API key", "Auth header", "No auth" or "Not declared"."""
    setup = setup or {}
    methods = []
    env = setup.get("env") or []
    headers = setup.get("headers") or []
    if any(isinstance(x, dict) and (x.get("isSecret") or x.get("isRequired")) for x in env):
        methods.append("API key")
    methods += [m for m in text_auth_methods(server) if m not in methods]
    if methods:
        return " or ".join(sorted(methods, key=("OAuth", "API key").index))
    if headers:
        return "Auth header"
    if setup.get("kind") == "local" and not setup.get("blocked"):
        return "No auth"
    return "Not declared"



# A small, HONEST recency timeline. The registry exposes a single publish moment
# (published_at == updated_at), so we render a lifecycle arc: how long the server
# has existed and how fresh it is — not fabricated commit history.
def _recency_phase(ud):
    if ud is None:
        return "unknown", "Freshness unknown"
    if ud < 1:
        return "active", "Updated today"
    if ud <= 7:
        return "active", "Updated this week"
    if ud <= 30:
        return "active", "Updated this month"
    if ud <= 120:
        return "maintained", "Maintained · updated this quarter"
    if ud <= 365:
        return "stale", "Quiet · no update in months"
    return "stale", "Dormant · over a year since update"


GENERIC_TITLES = {"site", "mcp", "mcp-server", "mcp server", "server", "api", "app", "tools"}


_ACRONYMS = {"mcp": "MCP", "api": "API", "ai": "AI", "sql": "SQL", "aws": "AWS", "gcp": "GCP", "s3": "S3", "llm": "LLM", "ui": "UI",
             "cli": "CLI", "sdk": "SDK", "pdf": "PDF", "seo": "SEO", "crm": "CRM", "http": "HTTP", "url": "URL", "db": "DB", "id": "ID", "io": "IO", "json": "JSON"}


def _monogram(label):
    """Two-letter mark. Playwright MCP -> PW (play + wright), two words -> their initials."""
    words = re.sub(r"\s+mcp\b", "", label or "", flags=re.I).strip() or "M"
    parts = re.findall(r"[A-Za-z0-9]+", words) or ["M"]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    word = parts[0]
    low = word.lower()
    for chunk in ("wright", "light", "smith", "stone", "wood", "berg"):
        i = low.find(chunk)
        if i > 0:
            return (word[0] + word[i]).upper()
    second = next((c for c in word[1:] if c.lower() not in "aeiou"), word[-1])
    return (word[0] + second).upper()


def display_name(title, name):
    """Readable server name. Publisher titles that are slug-shaped
    ("playwright-mcp", "mcp_aws_s3-server") become "Playwright MCP"; real titles stay."""
    if name in TITLE_OVERRIDES:
        return TITLE_OVERRIDES[name]
    base = re.sub(r"\s+", " ", (title or (name or "server").split("/")[-1])).strip()
    if re.fullmatch(r"[a-z0-9]+(?:\.[a-z0-9]+)+", base):
        return base  # a domain such as "ohmyho.st" is already a name
    if re.fullmatch(r"[a-z0-9]+(?:[-_.][a-z0-9]+)+|[a-z0-9]+", base):
        base = " ".join(_ACRONYMS.get(w, w.capitalize()) for w in re.split(r"[-_.]+", base) if w)
    return base


def seo_title(title, name, duplicate):
    """<=60-char title in the researched shape "<Name> MCP Server: Install & Config JSON".
    Generic or repeated publisher titles carry the registry name so they stay unique."""
    base = display_name(title, name)
    if (duplicate or base.lower() in GENERIC_TITLES) and name and name.lower() != base.lower():
        tag = f" ({name})"
        if len(base) + len(tag) > 60:
            room = 60 - len(tag) - 1
            base = (base[:room].rstrip(" -—·,(") + "…" + tag) if room >= 8 else name
        else:
            base += tag
    core = base if re.search(r"\bmcp\b", base, re.I) else f"{base} MCP Server"
    if re.search(r"\bmcp\b", base, re.I) and not re.search(r"\bserver\b", base, re.I) and "(" not in base:
        core = f"{base} Server"
    for full in (f"{core}: Install & Config JSON" + SUFFIX, f"{core}: Install & Config JSON", f"{core}" + SUFFIX, core, base):
        if len(full) <= 60:
            return full
    return base[:59].rstrip(" -—·,(") + "…"


# Registry namespaces owned by a product's maker (the registry authenticates
# namespace ownership). Used to label vendor entries and to let them keep the clean
# title when publisher titles collide.
VENDOR_NAMESPACES = {
    "github": ("io.github.github/",), "playwright": ("io.github.microsoft/playwright",), "notion": ("com.notion/",),
    "supabase": ("com.supabase/",), "sentry": ("io.github.getsentry/",), "filesystem": ("io.github.modelcontextprotocol/",),
    "context7": ("io.github.upstash/context7",),
}


def is_vendor(name, word):
    return any((name or "").lower().startswith(p) for p in VENDOR_NAMESPACES.get(word, ()))


def unique_titles(servers):
    """Final <title> per registry name, unique case-insensitively across all pages
    passed in. Within a collision the publisher whose namespace contains the name's
    first word keeps the clean title (io.github.github for "GitHub"), else the earliest
    published; every other member carries its registry name."""
    groups = {}
    for s in servers:
        groups.setdefault(seo_title(s.get("title"), s.get("name"), False).lower(), []).append(s)
    out = {}
    for members in groups.values():
        def rank(s):
            name = (s.get("name") or "").lower()
            first = (re.findall(r"[a-z0-9]+", display_name(s.get("title"), s.get("name")).lower()) or [""])[0]
            owner = (owner_of(s.get("name") or "")[0] or "").lower()
            return (0 if is_vendor(name, first) else 1, 0 if first and owner and (first == owner or owner.startswith(first)) else 1, s.get("published_at") or "9999", name)
        members = sorted(members, key=rank)
        out[members[0].get("name")] = seo_title(members[0].get("title"), members[0].get("name"), False)
        for s in members[1:]:
            out[s.get("name")] = seo_title(s.get("title"), s.get("name"), True)
    return out


INDEX_NPM = 100      # npm downloads in the latest week, credited to this server
INDEX_STARS = 10     # GitHub stars, credited once per repository
INDEX_DESCRIPTION = 40
STRONG_NPM = 1000     # weekly downloads that waive the description floor
STRONG_STARS = 100    # credited stars that waive it


def _repo_key(server):
    r = server.get("repository")
    r = (r.get("url") if isinstance(r, dict) else r) or ""
    return r.lower().rstrip("/").removesuffix(".git")


def mark_index_tier(rows):
    """Decide which server pages search engines are offered: the high-value tier only.

    A page qualifies with a real description (or any description plus strong use: STRONG_NPM weekly
    downloads or STRONG_STARS credited stars), a repository that is not archived, and real use:
    at least INDEX_NPM weekly npm downloads of its own, or a repository with INDEX_STARS stars.
    Stars belong to a repository, not to each server in it, so when several servers share one
    repository only the one with the most downloads (then the newest) earns them. Everything
    else stays published and linked, marked noindex."""
    holder = {}
    for x in rows:
        g, k = x.get("github") or {}, _repo_key(x)
        if k and (g.get("stars") or 0) >= INDEX_STARS:
            rank = (x.get("npm_weekly") or 0, x.get("updated_at") or "", x["name"])
            if k not in holder or rank > holder[k][0]:
                holder[k] = (rank, x["name"])
    for x in rows:
        g, k = x.get("github") or {}, _repo_key(x)
        words = len(" ".join((x.get("description") or "").split()))
        credited = k in holder and holder[k][1] == x["name"]
        used = (x.get("npm_weekly") or 0) >= INDEX_NPM or credited
        # Strong use outweighs a terse description ("Playwright Tools for MCP"): the page's value
        # is then its own data (trend, signals, alternatives), not the publisher's sentence.
        strong = (x.get("npm_weekly") or 0) >= STRONG_NPM or (credited and (g.get("stars") or 0) >= STRONG_STARS)
        described = words >= INDEX_DESCRIPTION or (words > 0 and strong)
        x["index_tier"] = bool(described and used and not g.get("archived")) or x.get("slug") in search_proven()
    return sum(x["index_tier"] for x in rows)


_SEARCH_PROVEN = None


def search_proven():
    """Slugs of server pages that earned search traffic (at least 1 click or 10 impressions
    in Search Console). They stay offered to search engines even when the usage tier misses them."""
    global _SEARCH_PROVEN
    if _SEARCH_PROVEN is None:
        try:
            import pathlib
            _SEARCH_PROVEN = frozenset(json.loads((pathlib.Path(__file__).resolve().parent / "search_proven.json").read_text())["slugs"])
        except (OSError, ValueError, KeyError):
            _SEARCH_PROVEN = frozenset()
    return _SEARCH_PROVEN


def indexable_first(rows):
    """Stable partition: indexable servers first, each group keeping its existing order."""
    return sorted(rows, key=lambda x: not indexable(x))


def indexable(server):
    return bool(server.get("index_tier"))


def seo_description(server, ident=False):
    """120-160 chars: the publisher description, then dated registry facts in
    priority order, each added only while the whole stays within 160.
    ident=True names the registry identity so publishers that reuse one
    description across servers still get a distinct snippet per page."""
    name = server.get("name") or ""
    if len(name) > 48:  # keep the namespace and the distinctive tail
        name = name[:20] + "…" + name[-27:]
    room = max(40, 110 - len(name) - 1) if ident else 110
    desc = re.sub(r"\s+", " ", (server.get("description") or "")).strip().rstrip(".")
    shown = TITLE_OVERRIDES.get(server.get("name") or "")
    if shown and shown not in desc:
        desc = (shown + ". " + desc).strip()
        room = min(room, 110)
    if len(desc) > room:
        desc = desc[:room - 3]
        desc = desc[:desc.rfind(" ")].rstrip(" ,.;:—-") + "…"
    kind = {"Remote": "Remote (hosted) MCP server", "Local": "Local (stdio) MCP server"}.get(server.get("transport"), "MCP server")
    if ident and name:
        kind += " " + name
    ids = server.get("pkg_ids") or {}
    day = (server.get("updated_at") or "")[:10]
    extras = [f"updated {day}" if day else "", f"v{server['version']}" if server.get("version") else ""]
    extras += [f"{k} {v}" for k, v in ids.items() if isinstance(v, str) and v and len(v) <= 40][:1]
    head = (desc + ". " if desc else "")
    facts = kind
    for x in filter(None, extras):
        if len(head + facts + ", " + x + ".") <= 160:
            facts += ", " + x
    text = head + facts + "."
    for tail in (" Install details from the official MCP registry.", " Listed in the official MCP registry."):
        if len(text) < 120 and len(text + tail) <= 160:
            text += tail
    return text


def unique_descriptions(servers):
    """Meta descriptions keyed by registry name; colliding ones name their identity."""
    base = {s.get("name"): seo_description(s) for s in servers}
    seen = {}
    for d in base.values():
        seen[d] = seen.get(d, 0) + 1
    return {s.get("name"): seo_description(s, True) if seen[base[s.get("name")]] > 1 else base[s.get("name")] for s in servers}


def _answer_summary(s, title, name, transport, version, setup=None):
    """The answer-first sentence used as the page lede and the FAQ's first answer."""
    setup = setup if setup is not None else client_setup(s)
    kind_txt = {"Remote": "remote (hosted)", "Local": "local (stdio)"}.get(transport, "")
    coord = next((v for v in (s.get("pkg_ids") or {}).values() if isinstance(v, str) and v), None)
    upd = (s.get("updated_at") or "")[:10]
    pkg_label = next((p.get("registryType") for p in (s.get("packages") or []) if isinstance(p, dict) and p.get("identifier") == coord), None)
    if transport == "Remote" and coord:
        summary = f"{display_name(title, name)} is an MCP server listed in the official MCP registry as {name}, available as a hosted (remote) endpoint and as the {pkg_label or 'published'} package {coord}."
    else:
        summary = f"{display_name(title, name)} is a {kind_txt + ' ' if kind_txt else ''}MCP server listed in the official MCP registry as {name}"
        if coord:
            summary += f", distributed as the {pkg_label or 'published'} package {coord}"
        summary += "."
    if version and version != "—" and upd:
        summary += f" Version {version} was last updated in the registry on {shell.human_day(upd)}."
    decl = (setup or {}).get("env") or (setup or {}).get("headers") or []
    if decl:
        secret = sum(1 for x in decl if x.get("isSecret"))
        what = "environment variable" if (setup or {}).get("env") else "HTTP header"
        summary += f" It declares {len(decl)} {what}{'s' if len(decl) != 1 else ''}" + (f", {secret} marked secret" if secret else "") + "."
    gh = s.get("github") if isinstance(s.get("github"), dict) else None
    if gh and isinstance(gh.get("stars"), int):
        summary += f" Its GitHub repository has {gh['stars']:,} stars" + (f" and was last pushed on {shell.human_day(gh['pushed_at'])}" if gh.get("pushed_at") else "") + "."
    return summary


QUICK_APPS = (
    ("Claude Code", ("Claude Code",), ""),
    ("Cursor", ("Claude Desktop / Cursor (mcpServers JSON)", "Cursor (mcpServers JSON)"), ""),
    ("Codex", ("Codex CLI", "Codex (~/.codex/config.toml)"), ""),
    ("ChatGPT", ("ChatGPT",), ""),
    ("Gemini", ("Gemini CLI",), ""),
    ("Windsurf", (), " hide-m"),
    ("Claude Desktop", ("Claude Desktop / Cursor (mcpServers JSON)",), " hide-m"),
)


def _quick_install(setup, e, attr):
    """Six AI-app commands in one block. Windsurf has no registry-specific command, so it reuses the Cursor JSON and says so."""
    blocks = dict((setup or {}).get("blocks") or [])

    def pick(labels):
        for lab in labels:
            if lab in blocks:
                return blocks[lab]
        return None

    cursor = pick(("Claude Desktop / Cursor (mcpServers JSON)", "Cursor (mcpServers JSON)"))
    items = []
    for name, labels, klass in QUICK_APPS:
        if name == "Windsurf":
            if cursor:
                items.append((name, cursor, "Windsurf reads mcp_config.json. The registry publishes no separate Windsurf command; this is the mcpServers JSON from the same declaration.", klass))
            continue
        code = pick(labels)
        if code:
            items.append((name, code, "", klass))
    if not items:
        return ""
    tabs = "".join(f'<button type="button" class="qtab{klass}{" on" if i == 0 else ""}" data-qtab="{i}">{e(n)}</button>' for i, (n, _, _, klass) in enumerate(items))
    panels = []
    for i, (n, code, note, _klass) in enumerate(items):
        prompt = "" if code[:1] in "{[" or "\n" in code else '<span class="pr">$</span>'
        words = e(code) if ("\n" in code or code[:1] in "{[") else shell.code_words(code)
        panels.append(
            f'<div class="qpanel{" on" if i == 0 else ""}" data-qpanel="{i}"><div class="code" data-copy="{attr(code)}">{prompt}<span class="tx" tabindex="0">{words}</span>'
            f'<button class="copy" type="button" aria-label="Copy {attr(n)} install">{shell.ICON_COPY}<span class="hide-m">Copy</span></button></div>'
            + (f'<p class="note">{e(note)}</p>' if note else "") + "</div>")
    panels = "".join(panels)
    return f'<div class="quick-install"><div class="tabs tw" role="group" aria-label="Install by AI app">{tabs}</div>{panels}</div>'


def _access_badges(name, transport, setup, server=None):
    bits = []
    owner, _kind = owner_of(name)
    if owner:
        shown_owner = owner[:1].upper() + owner[1:] if owner else owner
        bits.append(f'<span class="badge b-ok">{shell.ICON_SHIELD}Official · {html.escape(shown_owner)} namespace</span>')
    elif name and not name.startswith("io.github."):
        bits.append(f'<span class="badge b-ok">{shell.ICON_SHIELD}Official · Vendor namespace</span>')
    if transport == "Remote":
        bits.append('<span class="badge">Remote · HTTP</span>')
    elif transport == "Local":
        bits.append('<span class="badge">Local · stdio</span>')
    else:
        bits.append('<span class="badge">Transport not declared</span>')
    word = auth_label(server or {"transport": transport}, setup)
    if word == "No auth":
        bits.append(f'<span class="badge b-ok">{shell.ICON_LOCK}No auth</span>')
    elif word == "Not declared":
        bits.append('<span class="badge">Auth not declared</span>')
    else:
        bits.append(f'<span class="badge b-warn">{html.escape(word)}</span>')
    return '<div class="chips badges">' + "".join(bits) + "</div>"


def _annotation_note(annotations):
    """Human-readable MCP tool annotations, or '' when none of the known hints are present."""
    if not isinstance(annotations, dict):
        return ""
    bits = []
    if annotations.get("readOnlyHint") is True:
        bits.append("readOnlyHint: true")
    elif annotations.get("readOnlyHint") is False:
        bits.append("readOnlyHint: false")
    if annotations.get("destructiveHint") is True:
        bits.append("destructiveHint: true")
    elif annotations.get("destructiveHint") is False:
        bits.append("destructiveHint: false")
    if annotations.get("openWorldHint") is True:
        bits.append("openWorldHint: true")
    elif annotations.get("openWorldHint") is False:
        bits.append("openWorldHint: false")
    return ("Annotations: " + ", ".join(bits) + ".") if bits else ""


def _inspector(s, e):
    def rows(key, kind):
        raw = s.get(key)
        if not isinstance(raw, list):
            return ""
        out = []
        for row in raw[:12]:
            if isinstance(row, str) and row.strip():
                out.append(f'<div class="tl"><b>{e(row.strip())}</b><span class="badge">{kind}</span></div>')
            elif isinstance(row, dict) and row.get("name"):
                desc = str(row.get("description") or "")[:240]
                note = _annotation_note(row.get("annotations"))
                detail = " ".join(x for x in (desc, note) if x)
                badges = f'<span class="badge">{kind}</span>'
                if isinstance(row.get("annotations"), dict) and row["annotations"].get("readOnlyHint") is True:
                    badges += '<span class="badge b-ok">Read-only</span>'
                out.append(f'<div class="tl"><b>{e(row["name"])}</b><span>{badges}</span>' + (f"<p>{e(detail)}</p>" if detail else "") + "</div>")
        return "".join(out)
    body = rows("tools", "tool") + rows("prompts", "prompt") + rows("resources", "resource")
    if body and s.get("name") == "io.github.jakcmencz/sentinel-ir-mcp":
        body = ('<p class="run-note">Read-only means these tools do not modify the analysed project. '
                'Optional audit logging can still write call records to a local file.</p>') + body
    if not body:
        body = "<p class=\"run-note\">The registry record does not include a tool, prompt, or resource list. Those details live in the source repository, when the publisher linked one. This page does not invent them.</p>"
    certs = s.get("certifications") if isinstance(s.get("certifications"), list) else None
    if certs:
        items = []
        for cert in certs[:6]:
            if not isinstance(cert, dict):
                continue
            label = str(cert.get("label") or "").strip()
            detail = str(cert.get("detail") or "").strip()
            url = safe_url(cert.get("url"))
            if not label or not url:
                continue
            text = e(label) + (f" · {e(detail)}" if detail else "")
            items.append(f'<div class="tl"><b>{text}</b><span class="badge b-ok">Certified</span>'
                         f'<p><a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener nofollow">{e(url)}</a></p></div>')
        if items:
            body += ('<h3 class="d-h" style="margin-top:18px">Security attestations</h3>'
                     '<p class="run-note">Third-party attestations linked by the publisher. getmcpindex does not run the server or issue these badges.</p>'
                     + "".join(items))
    return f'<section class="d-card insp" id="capabilities"><h2 class="d-h">Tools, prompts and resources</h2>{body}</section>'


def generate_details(data, out_dir=None, badge_slugs=None, page_sink=None, titles=None, descriptions=None, pool=None, day=None, force_index=False, topics=None):
    """Static-generate /s/<slug>/index.html for every server — the SEO surface.
    Reuses the hub's exact header/nav/footer/theme (style.css). Shared head/footer
    built once for speed; only the per-server body is templated in the loop.
    `badge_slugs` (optional set) gates the "Embed this badge" block to only the
    servers that actually have a /badge/<slug>.svg (the capped set).
    """
    out_dir = out_dir or HERE
    shell.bind(data)
    badge_slugs = badge_slugs if badge_slugs is not None else set()
    servers = assign_slugs(data.get("servers", []))
    for s in servers:
        apply_listing_overrides(s)
    if pool is not None:
        for s in pool:
            apply_listing_overrides(s)

    # category index (freshest-first) — used to render "category peers" cross-links.
    by_cat = {}
    for s in servers:
        by_cat.setdefault(s.get("category") or "Other", []).append(s)
    cat_total = {c: len(v) for c, v in by_cat.items()}
    # alternatives come from every indexable server (current + extended), most used first
    import server_value
    day = day or data.get("generated_date") or ""
    alt_pool = {}
    for x in sorted((x for x in (pool if pool is not None else servers) if indexable(x)), key=lambda x: (server_value._usage(x), x.get("name") or ""), reverse=True):
        alt_pool.setdefault(x.get("category") or "Other", []).append(x)
    final_titles = titles if titles is not None else unique_titles(servers)
    final_descs = descriptions if descriptions is not None else unique_descriptions(servers)
    title_counts = {}
    for s in servers:
        k = display_name(s.get("title"), s.get("name")).lower()
        title_counts[k] = title_counts.get(k, 0) + 1

    s_root = os.path.join(out_dir, "s")
    # A discovery window is not a retirement decision. Keep prior public routes;
    # the held release still requires a reviewed union/retention manifest.
    if page_sink is None:
        os.makedirs(s_root, exist_ok=True)

    # built once: shared chrome from shell.py (same head, header and footer as every page)
    head_top = (
        '<!DOCTYPE html><html lang="en"><head>\n'
        '<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
    )
    head_static = shell.head(preload_display_fonts=False) + f'<meta property="og:site_name" content="{shell.BRAND}">'
    nav = '</head><body>' + shell.header()
    footer = shell.footer()
    ad_mid = ads.slot("mid")
    theme_js = shell.scripts() + '</body></html>'

    e = html.escape

    def attr(v):
        return html.escape(str(v if v is not None else ""), quote=True)

    npm_order = sorted((x for x in servers if isinstance(x.get("npm_weekly"), int)), key=lambda x: (-x["npm_weekly"], x.get("name") or ""))
    npm_rank = {x["name"]: i for i, x in enumerate(npm_order, 1)}
    count = 0
    for s in servers:
        slug = s["slug"]
        title = s.get("title") or s.get("name")
        name = s.get("name") or ""
        desc = (s.get("description") or "").strip()
        cat = s.get("category") or "Other"
        transport = s.get("transport") or "Unknown"
        health = s.get("health") or "unknown"
        version = s.get("version") or "—"
        ud = s.get("updated_days")
        regs = s.get("registries") or []
        repo = safe_url(s.get("repository"))
        web = safe_url(s.get("website"))
        canon = f"{SITE}/s/{slug}"
        cat_href = "/categories/" if cat == "Other" else f"/category/{category_slug(cat)}/"

        page_title = final_titles.get(name) or seo_title(title, name, False)
        meta_desc = final_descs.get(name) or seo_description(s)

        # JSON-LD: BreadcrumbList + SoftwareApplication
        sw = {
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            "name": title,
            "identifier": name,
            "applicationCategory": "DeveloperApplication",
            "applicationSubCategory": cat,
            "softwareVersion": version,
            "description": desc or meta_desc,
            "url": canon,
        }
        if repo:
            sw["codeRepository"] = repo
        if web:
            sw["sameAs"] = [web]
        if s.get("published_at"):
            sw["datePublished"] = s["published_at"]
        if s.get("updated_at"):
            sw["dateModified"] = s["updated_at"]
        crumbs = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": cat, "item": SITE + cat_href},
                {"@type": "ListItem", "position": 3, "name": title, "item": canon},
            ],
        }
        value = indexable(s)
        alts = []
        if value:
            setup_v = client_setup(s)
            alts = server_value.alternatives(s, alt_pool.get(cat, []))
            qa = server_value.faq(s, display_name(title, name), _answer_summary(s, title, name, transport, version, setup_v), setup_v, alts)
            value_html = server_value.trend_block(s, display_name(title, name)) + server_value.maintenance_block(s, day)
            alts_html = server_value.alternatives_block(s, alts, cat_href)
            faq_html = server_value.faq_block(qa)
        else:
            qa, value_html, alts_html, faq_html = [], "", "", ""
        ld = json.dumps([crumbs, sw] + ([server_value.faq_ld(qa)] if qa else []), separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

        head_dyn = (
            f"<title>{e(page_title)}</title>\n"
            f'<meta name="description" content="{attr(meta_desc)}">\n'
            f'<link rel="canonical" href="{attr(canon)}">\n'
            + ('' if (force_index or indexable(s)) else '<meta name="robots" content="noindex,follow">\n')
            + f'<meta property="og:title" content="{attr(title + " — MCP server")}">\n'
            f'<meta property="og:description" content="{attr(meta_desc)}">\n'
            f'<meta property="og:type" content="website">\n'
            f'<meta property="og:url" content="{attr(canon)}">\n'
            f'<meta property="og:image" content="{SITE}/og-20261030.png">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{attr(title + " — MCP server")}">\n'
            f'<meta name="twitter:description" content="{attr(meta_desc)}">\n'
            f'<meta name="twitter:image" content="{SITE}/og-20261030.png">\n'
            f'<script type="application/ld+json">{ld}</script>\n'
        )

        new_badge = '<p class="new-flag"><span class="new">New this week</span></p>' if s.get("is_new") else ""
        reg_html = "".join(f"<span>{e(r)}</span>" for r in regs) or '<span>—</span>'

        # ── registry-position movement: the climbed/slipped badge + an inverted
        #    rank-over-time sparkline (fits the mesh/index theme). rank_delta > 0
        #    means the server climbed toward the top of the freshest-first board. ──
        rank = s.get("rank")
        rank_delta = s.get("rank_delta")
        rhist = s.get("rank_history") or []
        peak = s.get("peak_rank", rank)
        if isinstance(rank_delta, int) and rank_delta > 0:
            move_badge = f'<span class="d-move up" title="Climbed {rank_delta} since the prior run">▲ {rank_delta}</span>'
            move_word = f"climbed {rank_delta} place{'s' if rank_delta != 1 else ''}"
        elif isinstance(rank_delta, int) and rank_delta < 0:
            move_badge = f'<span class="d-move dn" title="Slipped {abs(rank_delta)} since the prior run">▼ {abs(rank_delta)}</span>'
            move_word = f"slipped {abs(rank_delta)} place{'s' if abs(rank_delta) != 1 else ''}"
        elif isinstance(rank_delta, int):
            move_badge = '<span class="d-move flat" title="Held position">→</span>'
            move_word = "held position"
        else:
            move_badge = '<span class="d-move new" title="New to the tracked index">NEW</span>'
            move_word = "new to the tracked index"
        if len(rhist) >= 2:
            # invert so a climb reads as an upward line: use the series' own worst
            # (largest) rank as the baseline — worst→0, best→largest — self-contained,
            # no dependency on the outer server_count.
            _ranks = [int(p.get("rank", rank) or (rank or 1)) for p in rhist]
            _worst = max(_ranks)
            rank_series = [max(1, (_worst + 1) - rv) for rv in _ranks]
            rank_chart = f'<div class="mv-sparkwrap">{_spark_svg(rank_series, 720, 90)}</div>'
            rank_note = f"position over the last {len(rhist)} days tracked · best: #{peak}"
        else:
            rank_chart = ""
            rank_note = "position movement fills in as the index runs daily"
        rank_cur = f"#{rank}" if isinstance(rank, int) else "—"
        rank_best = f"#{peak}" if isinstance(peak, int) else "—"
        position_block = (
            '<section class="d-card position">'
            '<h2 class="d-h">Registry position over time</h2>'
            f'<p class="run-note">Where {e(title)} sits in the freshest-first index, tracked daily — '
            f'{move_word} since the prior run. {rank_note}.</p>'
            f'{rank_chart}'
            '<div class="d-grid pos-stats" style="margin-top:18px">'
            f'<div class="cell"><span>Current position</span><b>{rank_cur}</b></div>'
            f'<div class="cell"><span>Best position</span><b>{rank_best}</b></div>'
            f'<div class="cell"><span>Since prior run</span><b>{move_badge}</b></div>'
            '</div>'
            '</section>'
        )

        # ── derived context ──
        owner, owner_kind = owner_of(name)
        verb, reg_label, snippet, snippet_note = install_snippet(s)
        phase_cls, phase_label = _recency_phase(ud)
        health_word = {"active": "Registry updated within 30 days", "maintained": "Registry updated within 120 days",
                       "stale": "Quiet"}.get(health) or ""
        transport_note = {
            "Remote": "Hosted — runs on the provider's infrastructure; connect over HTTP/SSE.",
            "Local": "Local — runs on your machine over stdio (npx / uvx / docker / bundle).",
            "Unknown": "Transport not declared in the registry entry.",
        }.get(transport, "")
        # link only a repository the record (or a publisher override) supplies; never build one
        # from the io.github.<user>/<name> namespace (it produced 404s like agent-n41/studio-mcp)
        gh_url = repo

        # primary actions
        actions = []
        if repo:
            parsed = urllib.parse.urlsplit(repo)
            hostpath = ((parsed.hostname or "") + parsed.path).strip("/")
            actions.append(f'<a class="primary" href="{attr(repo)}" target="_blank" rel="noopener nofollow">Source <span class="hide-m">{e(hostpath)}</span>{shell.ICON_EXT}</a>')
        if web:
            actions.append(f'<a class="ghost" href="{attr(web)}" target="_blank" rel="noopener nofollow">Website ↗</a>')
        actions.append(f'<a class="ghost" href="https://registry.modelcontextprotocol.io/?search={urllib.parse.quote(name, safe="")}" target="_blank" rel="noopener nofollow">Registry entry {shell.ICON_EXT}</a>')
        npm_pkg = _pkg_ident(s, "npm")
        if npm_pkg:
            actions.append(f'<a class="ghost" href="https://www.npmjs.com/package/{urllib.parse.quote(npm_pkg)}" target="_blank" rel="noopener nofollow">npm {shell.ICON_EXT}</a>')
        actions_html = "".join(actions)

        lead = s.get("blurb") or desc
        desc_html = f'<p class="lead d-desc" style="margin-top:16px;font-size:18px">{e(lead)}</p>' if lead else ""

        # ── install / connect panel ──
        if snippet:
            verb_badge = f'<span class="run-verb">{e(verb)}</span>' if verb else ""
            quick = _quick_install(client_setup(s), e, attr)
            setup_now = client_setup(s)
            decl_now = (setup_now or {}).get("env") or (setup_now or {}).get("headers") or []
            needs_secret = any(isinstance(x, dict) and (x.get("isSecret") or x.get("isRequired")) for x in decl_now)
            foot = f"Needs Node {_NODE_MIN.get(npm_pkg, '18')}+. No keys or headers declared in the registry." if verb == "npx" and not needs_secret else snippet_note
            if _PLACEHOLDER.search(snippet) and PLACEHOLDER_NOTE not in foot:
                foot += " " + PLACEHOLDER_NOTE
            note = f'<p class="note" style="margin-top:10px">{e(foot)}</p>'
            if quick:
                install_inner = quick + note
            elif verb == "remote":
                install_inner = (
                    f'<div class="run-head"><span class="run-label">Connect · {e(reg_label)}</span>{verb_badge}</div>'
                    f'<pre class="code" data-copy="{attr(snippet)}"><code tabindex="0">{shell.code_words(snippet)}</code><button class="copy" type="button" aria-label="Copy">{shell.ICON_COPY}<span>Copy</span></button></pre>'
                    + note
                )
            else:
                install_inner = (
                    f'<div class="run-head"><span class="run-label">Install · {e(reg_label)}</span>{verb_badge}</div>'
                    f'<pre class="code" data-copy="{attr(snippet)}"><code tabindex="0"><span class="prompt">$</span> {shell.code_words(snippet)}</code><button class="copy" type="button" aria-label="Copy">{shell.ICON_COPY}<span>Copy</span></button></pre>'
                    + note
                )
            install_block = f'<section class="card install-line" id="install"><div class="sec-h" style="margin-bottom:12px"><h2>Install in one line</h2><span class="dim">Pick your AI app</span></div>{install_inner}</section>'
        else:
            install_block = ('<section class="card install-line" id="install"><div class="sec-h" style="margin-bottom:12px"><h2>Install in one line</h2><span class="dim">Pick your AI app</span></div>'
                             f'<p class="run-note">{e(snippet_note)}</p></section>')

        # ── recency lifecycle arc (honest: existence span + freshness) ──
        # position the freshness marker on a log-ish 0–365d axis
        pos = 100.0
        if ud is not None:
            pos = max(2.0, min(98.0, (1 - (math.log10(max(ud, 0.3) + 1) / math.log10(366))) * 100))
        recency_block = (
            '<section class="d-card recency">'
            '<h2 class="d-h">Freshness</h2>'
            f'<div class="rec-state {phase_cls}"><span class="d {phase_cls}"></span>{e(phase_label)}</div>'
            '<div class="rec-track" aria-hidden="true">'
            '<div class="rec-scale">' + "".join(
                f'<span style="left:{(1 - math.log10(d + 1) / math.log10(366)) * 100:.1f}%">{lbl}</span>'
                for d, lbl in ((365, "1yr+"), (120, "4mo"), (30, "1mo"), (0, "today"))) + '</div>'
            '<div class="rec-bar"><i class="rec-fill" style="width:' + f'{pos:.1f}%' + '"></i>'
            f'<i class="rec-dot {phase_cls}" style="left:{pos:.1f}%"></i></div>'
            '</div>'
            f'<p class="run-note">Last registry update {e(_fmt_days(ud))} · published {e(_fmt_date(s.get("published_at")))}.</p>'
            '</section>'
        )

        # ── answer-first summary + per-client setup (registry declarations only) ──
        setup = client_setup(s)
        summary = _answer_summary(s, title, name, transport, version, setup)
        decl = (setup or {}).get("env") or (setup or {}).get("headers") or []
        gh = s.get("github") if isinstance(s.get("github"), dict) else None
        summary_html = f'<p class="d-lede" id="summary">{e(summary)}</p>'
        setup_block = ""
        if setup and setup.get("blocks"):
            groups = []
            for label, code in setup["blocks"]:
                tab = re.sub(r" \(.*\)$", "", label)
                tab = {"Codex CLI": "Codex", "OpenCode (opencode.json)": "OpenCode"}.get(tab, tab)
                if not groups or groups[-1][0] != tab:
                    groups.append((tab, []))
                groups[-1][1].append((label, code))
            tabs_html = "".join(
                f'<button type="button" class="tab{" on" if i == 0 else ""}" role="tab" id="tab-{i}" aria-controls="panel-{i}" aria-selected="{"true" if i == 0 else "false"}" tabindex="{0 if i == 0 else -1}">{e(tab)}</button>'
                for i, (tab, _) in enumerate(groups))
            panels = "".join(
                f'<div class="tabpanel{" on" if i == 0 else ""}" role="tabpanel" id="panel-{i}" aria-labelledby="tab-{i}">'
                + "".join(f'<div class="run-head"><span class="run-label">{e(label)}</span></div>'
                          f'<pre class="code" data-copy="{attr(code)}"><code tabindex="0">{shell.code_words(code)}</code><button class="copy" type="button" aria-label="Copy {attr(label)} setup">{shell.ICON_COPY}<span>Copy</span></button></pre>'
                          for label, code in items) + '</div>'
                for i, (_, items) in enumerate(groups))
            blocks = f'<div class="tabs" role="tablist" aria-label="MCP client">{tabs_html}</div>{panels}'
            rows_ = "".join(
                f'<li><code>{e(x["name"])}</code>' + (" · required" if x.get("isRequired") else " · optional") + (" · secret" if x.get("isSecret") else "")
                + (f' — {e(str(x.get("description"))[:200])}' if x.get("description") else "") + "</li>"
                for x in decl[:12])
            req_html = (f'<h3 class="d-h" style="margin-top:18px">Declared {"environment variables" if setup.get("env") else "headers"}</h3><ul class="decl">{rows_}</ul>') if rows_ else ""
            setup_block = ('<section class="d-card run" id="setup"><h2 class="d-h">Set up in your MCP client</h2>' + blocks + req_html
                           + '<p class="run-note">Generated from the publisher\'s registry declaration; replace <code>&lt;…&gt;</code> placeholders with your own values. Not executed or tested here.</p></section>')
        elif setup and setup.get("blocked"):
            setup_block = f'<section class="d-card run" id="setup"><h2 class="d-h">Set up in your MCP client</h2><p class="run-note">{e(setup["blocked"])}</p></section>'

        # ── popularity signals (GitHub + npm), each with its fetch date ──
        # stars, forks, last commit, npm/week and the license already show in the stat cards and Trust & access; this strip adds only the rank and an archived warning
        chips = []
        if gh and isinstance(gh.get("stars"), int) and gh.get("archived"):
            chips.append('<span class="stat warn">Repository archived</span>')
        if isinstance(s.get("npm_weekly"), int):
            place = npm_rank.get(name)
            if place:
                chips.append(f'<span class="stat"><b>#{place}</b> of {len(npm_order):,} by weekly npm installs</span>')
        notes = ([f'GitHub data fetched {e(shell.human_day(gh.get("fetched") or ""))}'] if gh else []) + ([f'npm: 7 days to {e(shell.human_day(s.get("npm_fetched") or ""))}'] if isinstance(s.get("npm_weekly"), int) else [])
        signals_html = ((f'<div class="d-stats" id="popularity">{"".join(chips)}</div>' if chips else "")
                        + (f'<p class="run-note">{" · ".join(notes)}.</p>' if notes else ""))

        # ── facts grid (exactly 6 cells → clean 3×2; "Last updated" lives in the
        #    Freshness card, so it's omitted here to avoid a ragged 7th cell) ──
        if owner:
            owner_disp = f"{e(owner)}" + (' <span class="kind">github</span>' if owner_kind == "github" else "")
            if gh_url:
                owner_b = f'<a class="cell-link" href="{attr(gh_url)}" target="_blank" rel="noopener nofollow">{owner_disp} ↗</a>'
            else:
                owner_b = owner_disp
        else:
            owner_b = '<span style="color:var(--muted)">—</span>'
        facts = (
            '<div class="d-grid" id="facts">'
            f'<div class="cell"><span>Category</span><b><a class="cell-link" href="{cat_href}">{e(cat)}</a></b></div>'
            f'<div class="cell"><span>Transport</span><b>{e(transport)}</b></div>'
            + (f'<div class="cell"><span>Registry freshness</span><b><span class="d {e(health)}"></span>{e(health_word)}</b></div>' if health_word else "")
            + f'<div class="cell"><span>Version</span><b>{e(version)}</b></div>'
            + f'<div class="cell reg"><span>Distribution</span><b>{reg_html}</b></div>'
            + f'<div class="cell"><span>Maintainer</span><b>{owner_b}</b></div>'
            '</div>'
        )

        # ── category peers (cross-links to keep the directory connected) ──
        peers = [p for p in by_cat.get(cat, []) if p.get("slug") != slug][:8]
        peers_block = ""
        if peers:
            chips = "".join(
                f'<a class="peer" href="/s/{e(p["slug"])}"><span class="pd {e(p.get("health") or "unknown")}"></span>'
                f'<span class="pn">{e(p.get("title") or p.get("name"))}</span>'
                f'<span class="pm">{e(p.get("transport") or "")}</span></a>'
                for p in peers
            )
            more_n = cat_total.get(cat, 0) - 1
            more_link = (f'<a class="peer-all" href="{cat_href}">Browse all {more_n} in {e(cat)} →</a>'
                         if more_n > len(peers) else "")
            peers_block = (
                '<section class="d-card peers">'
                f'<h2 class="d-h">More in {e(cat)} <span class="d-h-n">{cat_total.get(cat,0)}</span></h2>'
                f'<div class="peer-grid">{chips}</div>{more_link}'
                '</section>'
            )

        about_block = (
            '<section class="d-card about" id="about">'
            '<h2 class="d-h">About this server</h2>'
            f'<p class="about-p">{e(desc) if desc else e(title) + " is a " + transport.lower() + " Model Context Protocol server."}</p>'
            f'<p class="about-p sub">{e(transport_note)} Indexed under <b>{e(cat)}</b>, alongside {cat_total.get(cat,0)-1} other server{"s" if cat_total.get(cat,0)!=2 else ""}. '
            + ('Health is freshness-derived from the registry\'s last-update timestamp; this index does not run the server. The tool list below was confirmed from the publisher source.'
               if isinstance(s.get("tools"), list) and s.get("tools") else
               'Health is freshness-derived from the registry\'s last-update timestamp; this index does not run the server, so capabilities and tool lists live in the source repository.')
            + '</p>'
            '</section>'
        )

        # ── "Listed on getmcpindex" README badge (every page). The packed detail function sits
        #    within ~26 MB of its cap: full snippets cost ~400 compressed bytes and even a text stub
        #    ~120 on each of ~60k pages (Dec 16 measurement), so the page ships an empty slot (~17 bytes)
        #    and site.js builds the section from the canonical URL. The badge image is one route for
        #    every slug (api/badge.js), not per-server files.
        embed_block = ('<div id="badge" data-badge hidden></div>'
                      '<noscript><p class="run-note">Maintain this server? <a href="/badge/">Add the getmcpindex badge to your README</a>.</p></noscript>')

        npm_w = s.get("npm_weekly") if isinstance(s.get("npm_weekly"), int) else None
        shown = display_name(title, name)
        mono = _monogram(shown)
        ver = s.get("version")
        ns_line = f'<span class="slug">{e(name)}</span>' + (f'<span class="sep"> · </span><span class="ver">v{e(ver)}</span>' if ver and ver not in ("—", "-") else "")
        badges = _access_badges(name, transport, setup, s)
        extra_pills = []
        if _pkg_ident(s, "npm") or "npm" in (s.get("registries") or []):
            extra_pills.append('<span class="badge">npm</span>')
        if gh and gh.get("license"):
            extra_pills.append(f'<span class="badge">{e(gh["license"])}</span>')
        if extra_pills:
            badges = badges.replace("</div>", "".join(extra_pills) + "</div>", 1)
        def short_count(n):
            n = int(n)
            if abs(n) >= 1_000_000:
                return f"{n / 1_000_000:.2f}M"
            return f"{n:,}"
        stat_cards = []
        if npm_w:
            stat_cards.append(f'<div class="card stat"><div class="v">{short_count(npm_w)}</div><div class="k">npm / week</div></div>')
        if gh and isinstance(gh.get("stars"), int):
            stat_cards.append(f'<div class="card stat"><div class="v">{gh["stars"]:,}</div><div class="k">GitHub stars</div></div>')
            stat_cards.append(f'<div class="card stat"><div class="v">{int(gh.get("forks") or 0):,}</div><div class="k">Forks</div></div>')
        if gh and gh.get("pushed_at"):
            stat_cards.append(f'<div class="card stat"><div class="v">{e(shell.human_short(gh["pushed_at"]))}</div><div class="k">Last commit</div></div>')
        stats_html = f'<div class="grid g4 m2" style="margin-top:24px">{"".join(stat_cards)}</div>' if stat_cards else ""
        prov_bits = []
        if gh and gh.get("fetched"):
            prov_bits.append(f"GitHub read {shell.human_short(gh['fetched'])}")
        if isinstance(s.get("npm_weekly"), int) and s.get("npm_fetched"):
            prov_bits.append(f"npm 7 days to {shell.human_short(s.get('npm_fetched'))}")
        if s.get("updated_at"):
            prov_bits.append(f"registry updated {shell.human_short(s.get('updated_at'))}")
        prov_html = f'<p class="note" style="margin-top:8px">{" · ".join(prov_bits)}.</p>' if prov_bits else ""
        auth_word = auth_label(s, client_setup(s))
        if auth_word == "No auth":
            auth_word = "None"
        transport_word = {"Local": "stdio", "Remote": "HTTP"}.get(transport, transport or "—")
        trust = ["<dt>Registry</dt><dd><span class=\"badge b-ok\">" + shell.ICON_SHIELD + "Verified</span></dd>",
                 f"<dt>Publisher</dt><dd>{e(owner or '—')}</dd>",
                 f"<dt>Auth</dt><dd>{e(auth_word)}</dd>",
                 f"<dt>Transport</dt><dd>{e(transport_word)}</dd>"]
        if isinstance(gh, dict) and "license" in gh:  # absent means never fetched; None means GitHub found no license
            trust.append(f"<dt>License</dt><dd>{e(gh['license'])}</dd>" if gh.get("license") else "<dt>License</dt><dd>None detected by GitHub</dd>")
        trust.append(f"<dt>Version</dt><dd class=\"n\">{e(version)}</dd>")
        trust.append(f"<dt>Category</dt><dd>{e(cat)}</dd>")
        certs = s.get("certifications") if isinstance(s.get("certifications"), list) else None
        if certs:
            links = []
            for cert in certs[:6]:
                if not isinstance(cert, dict):
                    continue
                url = safe_url(cert.get("url"))
                detail = str(cert.get("detail") or cert.get("label") or "").strip()
                short = "Core engine" if "core engine" in detail else "MCP server" if "MCP server" in detail else detail
                if url and short:
                    links.append(f'<a href="{attr(url)}" target="_blank" rel="noopener nofollow">{e(short)}</a>')
            if links:
                trust.append("<dt>OpenSSF</dt><dd>OSPS Baseline Level 1 · " + " · ".join(links) + "</dd>")
        npm_order = sorted((x for x in servers if isinstance(x.get("npm_weekly"), int)), key=lambda x: -x["npm_weekly"])
        place = next((i for i, x in enumerate(npm_order, 1) if x.get("name") == name), None)
        listed_n = data.get("server_count") if isinstance(data.get("server_count"), int) else len(servers)
        momentum = ""
        if npm_w:
            rank_bit = f" · #{place} of {listed_n:,}" if place else ""
            momentum = (f'<div class="card"><b>Momentum</b><div class="n" style="font-size:28px;margin-top:10px">{npm_w:,}</div>'
                        f'<p class="muted" style="font-size:14px">npm installs, last 7 days{rank_bit}</p><div class="bar"><i style="width:100%"></i></div></div>')

        def alt_metric(x):
            weekly = x.get("npm_weekly")
            if isinstance(weekly, int) and weekly >= 1_000_000:
                return f"{weekly / 1_000_000:.2f}M/wk"
            if isinstance(weekly, int) and weekly > 0:
                return f"{weekly:,}/wk"
            return "Remote" if x.get("transport") == "Remote" else "Local"

        alt_rows = "".join(
            f'<a href="/s/{e(x["slug"])}" style="display:flex;justify-content:space-between;align-items:center;gap:12px;min-height:52px;border-top:1px solid var(--line)">'
            f'<span style="min-width:0"><b style="display:block;font-size:15px">{e(x.get("title") or x.get("name"))}</b>'
            f'<span class="mono dim" style="display:block;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{e(x.get("name") or "")}</span></span>'
            f'<span class="n muted" style="font-size:13px;flex:none">{e(alt_metric(x))}</span></a>'
            for x in (alts or [])[:3])
        alt_card = f'<div class="card"><b>Alternatives</b><div style="margin-top:8px">{alt_rows}</div></div>'
        hub_rows = "".join(
            f'<a href="/servers/{e(hs)}/" style="display:flex;justify-content:space-between;align-items:center;gap:12px;min-height:44px;border-top:1px solid var(--line)">'
            f'<b style="font-size:15px;min-width:0">{e(hl)} MCP servers</b><span class="n muted" style="font-size:13px;flex:none">{hn:,}</span></a>'
            for hs, hl, hn in ((topics or {}).get(name) or [])[:3])
        hub_card = f'<div class="card"><b>Product hubs</b><div style="margin-top:8px">{hub_rows}</div></div>' if hub_rows else ""

        aside = ('<aside class="stack" aria-label="Trust and access" style="position:sticky;top:84px">'
                 f'<div class="card"><b>Trust &amp; access</b><dl class="kv" style="margin-top:14px">{"".join(trust)}</dl></div>'
                 f'{momentum}{alt_card}{hub_card}</aside>')
        body = (
            '<main class="detail"><div class="wrap">'
            '<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><i>/</i>'
            f'<a href="{cat_href}">{e(cat)}</a><i>/</i>'
            f'<span>{e(title)}</span></nav>'
            '<div class="side" style="margin-top:20px"><div class="d-main" style="min-width:0">'
            f'<div class="srv"><span class="mark">{e(mono)}</span><div style="min-width:0">'
            f'<h1>{e(shown)}</h1>'
            f'{new_badge}'
            f'<div class="mono dim">{ns_line}</div></div></div>'
            f'<div class="chips" style="margin-top:16px">{badges}</div>'
            f'{desc_html}{install_block}'
            f'<div class="ext"><div class="d-actions">{actions_html}</div></div>'
            f'{stats_html}{prov_html}'
            f'{summary_html}{signals_html}'
            f'{facts}'
            f'{ad_mid}'
            f'{recency_block}'
            f'{value_html}'
            f'{about_block}'
            f'{_inspector(s, e)}'
            f'<section class="aimod" id="ai-config"><h2 class="d-h">AI config and compatibility</h2>'
            f'<p class="run-note">Describe your setup to get a note. It is built from the registry entry below and never invents a package.</p>'
            f'<form class="ai-config" data-slug="{attr(slug)}"><label for="ai-note-{attr(slug)}">Your setup</label>'
            f'<input id="ai-note-{attr(slug)}" name="note" maxlength="300" autocomplete="off" placeholder="Cursor on Windows, no API keys">'
            f'<button class="btn-line" type="submit">Generate</button></form><div class="ai-out" hidden></div></section>'
            f'{setup_block}'
            f'{alts_html or ""}'
            f'{faq_html}'
            f'{embed_block}'
            '<div class="d-meta">'
            f'<div>Published · <b>{e(shell.human_day(s.get("published_at") or ""))}</b></div>'
            f'<div>Updated · <b>{e(shell.human_day(s.get("updated_at") or ""))}</b></div>'
            f'<div>Source · <b>official Model Context Protocol registry</b></div>'
            f'</div></div>{aside}</div></div></main>'
        )

        page = head_top + head_dyn + head_static + nav + body + footer + theme_js
        if page_sink is not None:
            page_sink(slug, page.encode('utf-8'))
        else:
            d = os.path.join(s_root, slug)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "index.html"), "w") as f:
                f.write(page)
        count += 1

    if page_sink is None:
        write_sitemap(servers, out_dir)
        write_llms_txt(data, out_dir)
    print(f"generated {count} detail pages under s/", file=sys.stderr)
    return count


def write_sitemap(servers, out_dir=None):
    out_dir = out_dir or HERE
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
             f'  <url><loc>{SITE}/</loc><changefreq>daily</changefreq><priority>1.0</priority></url>']
    for s in servers:
        lines.append(f'  <url><loc>{SITE}/s/{s["slug"]}</loc><changefreq>weekly</changefreq><priority>0.6</priority></url>')
    lines.append('</urlset>')
    with open(os.path.join(out_dir, "sitemap.xml"), "w") as f:
        f.write("\n".join(lines) + "\n")


def write_llms_txt(data, out_dir=None):
    out_dir = out_dir or HERE
    sc = data.get("server_count", len(data.get("servers", [])))
    txt = f"""# getmcpindex

> A living, searchable index of every server in the official Model Context Protocol (MCP) registry — categorized, freshness-tracked, and updated daily at Kymata Labs.

getmcpindex is the registry of record made browsable. It pulls the official MCP registry (registry.modelcontextprotocol.io) once per day, dedupes to the latest version of each server, infers a category, and computes freshness (active / maintained / stale) from each server's last update. No data is hand-maintained or fabricated — every field comes from the registry response.

- Servers indexed: {sc}
- Source: registry.modelcontextprotocol.io (official MCP registry)
- Update cadence: daily
- Publisher: Kymata Labs (https://kymatalabs.com/)
- License of underlying data: the official MCP registry

## Routes

- `/` — the searchable hub: full-text search, category / transport / health filters, sortable columns, "new this week".
- `/s/<slug>` — one static page per server, where `<slug>` is the URL-safe form of the server's registry name. Each page carries the server's full data (title, description, version, transport, registries, category, health, published/updated dates) plus outbound links to its repository and website.
- `/sitemap.xml` — every page, regenerated each build.

## Notes for agents

- Slugs are lowercase, non-alphanumeric runs collapsed to a single hyphen (e.g. `io.github.acme/server` → `io-github-acme-server`).
- "Health" is freshness-derived: active ≤30d, maintained ≤120d, stale otherwise.
- To search programmatically, the hub supports `/?q=<term>`.
"""
    with open(os.path.join(out_dir, "llms.txt"), "w") as f:
        f.write(txt)


def main():
    from release_guard import PublicationHeld, require_reviewed_pipeline
    try:
        require_reviewed_pipeline()
    except PublicationHeld as error:
        print(str(error), file=sys.stderr)
        return 2
    # read the prior data.json to extend each server's rank_history — the daily
    # "registry position" series (rank = position in the freshest-first list; the
    # score behind that rank is the server's updated_at timestamp). Keyed on the
    # stable server id (`name`, the reverse-DNS registry name). Same cold-start as
    # any history series: on day one deltas are None and the UI shows a "new" state.
    prior_rankh = {}
    _prior_path = os.path.join(HERE, "data.json")
    if os.path.exists(_prior_path):
        try:
            _prev = json.load(open(_prior_path))
            for _r in _prev.get("servers", []):
                prior_rankh[_r["name"]] = _r.get("rank_history", [])
        except Exception:
            pass

    seen = {}   # name -> entry (keep isLatest / newest publishedAt)
    cursor = None
    pages = 0
    while pages < MAX_PAGES:
        url = REGISTRY + "?limit=100" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
        data = fetch(url)
        if not data or "servers" not in data:
            break
        for item in data["servers"]:
            s = item.get("server", {})
            meta = (item.get("_meta") or {}).get("io.modelcontextprotocol.registry/official", {}) or {}
            name = s.get("name")
            if not name:
                continue
            if meta.get("status") and meta.get("status") != "active":
                continue
            cur = {
                "name": name,
                "title": display_name(s.get("title"), name),
                "description": s.get("description", ""),
                "version": s.get("version"),
                "transport": transport_of(s),
                "registries": registries(s),
                # compact {registryType: identifier} so install snippets use the REAL
                # package coordinate (e.g. @scope/pkg) instead of guessing from the name.
                "pkg_ids": {p.get("registryType"): p.get("identifier")
                            for p in (s.get("packages") or [])
                            if p.get("registryType") and p.get("identifier")},
                "repository": repository_for(name, s.get("repository")),
                "website": website_for(name, s.get("websiteUrl")),
                "published_at": meta.get("publishedAt"),
                "updated_at": meta.get("updatedAt") or meta.get("publishedAt"),
                "is_latest": bool(meta.get("isLatest")),
            }
            prev = seen.get(name)
            # keep the latest: prefer isLatest, else the most recently updated
            if prev is None:
                seen[name] = cur
            elif cur["is_latest"] and not prev["is_latest"]:
                seen[name] = cur
            elif (cur["updated_at"] or "") > (prev["updated_at"] or "") and not prev["is_latest"]:
                seen[name] = cur
        pages += 1
        cursor = (data.get("metadata") or {}).get("nextCursor")
        if not cursor:
            break

    items = list(seen.values())
    for it in items:
        it["category"] = category_for(it.get("name"), it.get("title"), it.get("description"))
        apply_listing_overrides(it)
        d = days_since(it["updated_at"])
        it["updated_days"] = round(d, 1) if d is not None else None
        if d is None:
            it["health"] = "unknown"
        elif d <= 30:
            it["health"] = "active"
        elif d <= 120:
            it["health"] = "maintained"
        else:
            it["health"] = "stale"
        pd = days_since(it["published_at"])
        it["is_new"] = pd is not None and pd <= 7

    # sort: freshest first (most recently updated)
    items.sort(key=lambda x: x["updated_at"] or "", reverse=True)

    # ── movement tracking ─────────────────────────────────────────────────────
    # rank = 1-based position in the freshest-first display list. Append today's
    # (rank, score=updated_at) to each server's rank_history (capped 90 days), then
    # derive position movement vs the most recent PRIOR day. rank_delta > 0 means the
    # server CLIMBED (a smaller rank number is better — closer to the top). On day one
    # there is no prior, so deltas are None and the UI shows a "new"/no-change state.
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for i, it in enumerate(items):
        it["rank"] = i + 1
        rh = list(prior_rankh.get(it["name"], []))
        # only PRIOR points with a real int rank are comparable (a malformed/None rank
        # in the persisted history must never crash the daily cron build).
        prior_pts = [p for p in rh if p.get("date") != today and isinstance(p.get("rank"), int)]
        if not rh or rh[-1].get("date") != today:
            rh.append({"date": today, "rank": it["rank"], "score": it["updated_at"]})
        rh = rh[-90:]
        it["rank_history"] = rh
        if prior_pts:
            prev_rank = prior_pts[-1].get("rank")
            it["rank_prev"] = prev_rank
            it["rank_delta"] = prev_rank - it["rank"]   # prior_pts are int-rank only
            it["peak_rank"] = min([p["rank"] for p in prior_pts] + [it["rank"]])
            it["tracked_days"] = len(prior_pts) + 1
        else:
            it["rank_prev"] = None
            it["rank_delta"] = None       # None == new/untracked (distinct from 0 == held)
            it["peak_rank"] = it["rank"]
            it["tracked_days"] = 1

    # biggest climbers over the tracked window — the "Movers" strip. Default-guard the
    # sort keys so a malformed record can never crash the daily cron build (production
    # blast radius). Falls back to the newest-published servers on day one (before any
    # position history exists) so the strip is never empty.
    climbers = [x for x in items if isinstance(x.get("rank_delta"), int) and x["rank_delta"] > 0]
    movers = sorted(climbers, key=lambda x: (x["rank_delta"], -(x.get("rank") or 0)),
                    reverse=True)[:5]
    if not movers:
        # day-one fallback: newest servers. Sort by a stable key (updated_at desc, then
        # name) so the build output is deterministic across runs with identical input.
        movers = sorted([x for x in items if x.get("is_new")],
                        key=lambda x: (x.get("updated_at") or "", x.get("name") or ""),
                        reverse=True)[:5]

    cats = {}
    for it in items:
        cats[it["category"]] = cats.get(it["category"], 0) + 1
    new_this_week = [x["name"] for x in items if x["is_new"]][:12]

    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generated_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "registry.modelcontextprotocol.io (official MCP registry)",
        "server_count": len(items),
        "new_this_week": len([x for x in items if x["is_new"]]),
        "active_count": len([x for x in items if x["health"] == "active"]),
        "categories": sorted(cats.keys()),
        "category_counts": cats,
        "new_names": new_this_week,
        "movers": [{"name": m["name"], "title": m.get("title"), "slug": slugify(m["name"]),
                    "category": m.get("category"), "rank": m["rank"],
                    "rank_delta": m.get("rank_delta"), "is_new": bool(m.get("is_new"))}
                   for m in movers],
        "servers": items,
    }
    json.dump(data, open(os.path.join(HERE, "data.json"), "w"), indent=2)
    print(f"wrote data.json: {len(items)} servers, {data['new_this_week']} new this week, {data['active_count']} active", file=sys.stderr)
    # assign stable slugs once, up front, so badges + feed + detail pages all agree.
    assign_slugs(data["servers"])
    # public distribution surface: capped rank badges (/badge/<slug>.svg) + feed.json API.
    badge_slugs = generate_badges(data["servers"])
    generate_feed(data, badge_slugs=badge_slugs)
    generate_rss(data)
    # static-generate the SEO surface: /s/<slug> detail pages + sitemap + llms.txt
    generate_details(data, badge_slugs=badge_slugs)
    # resilience guard: the registry has thousands of servers; a run that returns far
    # fewer means the API hiccupped mid-pagination. Refuse to publish a gutted index —
    # fail so the cron skips commit+deploy and the last-good page stays live.
    if len(items) < 500:
        print(f"GUARD: only {len(items)} servers (< 500); refusing to publish a partial index.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
