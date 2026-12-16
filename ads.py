"""AdSense slots for getmcpindex (Niko, Dec 16, 2026), built like percentease, calcmycompound and keyspoken.

Nothing renders unless all three operator flags are "true" in the build environment (GitHub Actions repository
variables, passed to the build step in update.yml and reviewed-refresh.yml). The flags are not visitor consent:
Google's own consent message (Funding Choices), loaded with the AdSense SDK, asks visitors where the law requires.
A slot is a labelled box of fixed size holding a house card under the ad unit, so no ad state moves the page.
advertising.js loads the SDK on the first interaction and requests each unit once, near the viewport.
"""
import os

CLIENT = "ca-pub-6925791999163076"
HOST = "getmcpindex.com"
FLAGS = ("NEXT_PUBLIC_ADS_ENABLED", "NEXT_PUBLIC_ADS_APPROVED", "NEXT_PUBLIC_ADS_CONSENT_READY")
# Responsive display unit wired since the first ads prep (ADVERTISING.md); ADS_SLOT overrides it, "" mounts no unit.
DEFAULT_SLOT = "6939405217"
FEED_EVERY = 12
# kind: (house link, title, call to action). The house card shows until an ad fills the box.
HOUSE = {
    "hero": ("/best-mcp-servers/", "The best MCP servers, ranked by installs", "See the list"),
    "feed": ("/guides/", "Set up any MCP server in Claude Code or Cursor", "Read the guides"),
    "mid": ("/guides/", "Set up any MCP server in Claude Code, Cursor or Codex", "Read the guides"),
    "end": ("/best-mcp-servers/", "The best MCP servers, ranked by weekly installs", "See the list"),
}
OTHER = {"/best-mcp-servers/": ("/guides/", "Set up any MCP server in Claude Code, Cursor or Codex", "Read the guides"),
         "/guides/": ("/best-mcp-servers/", "The best MCP servers, ranked by weekly installs", "See the list")}


def enabled(env=None):
    env = os.environ if env is None else env
    return all(env.get(k) == "true" for k in FLAGS)


def meta():
    """Site ownership for AdSense review. Always present, ads on or off."""
    return f'<meta name="google-adsense-account" content="{CLIENT}">'


def slot(kind, env=None, path=""):
    env = os.environ if env is None else env
    if not enabled(env):
        return ""
    href, title, cta = HOUSE[kind]
    if href == path:
        href, title, cta = OTHER[href]
    sid = env.get("ADS_SLOT", DEFAULT_SLOT)
    unit = (f'<ins class="ad__unit" data-ad-client="{CLIENT}" data-ad-slot="{sid}" data-restrict-data-processing="1"></ins>'
            if sid.isdigit() else "")
    return (f'<aside class="ad ad--{kind}" aria-label="Advertisement" data-ad-frame="{kind}"><div class="ad__label">Advertisement</div>'
            f'<div class="ad__body"><a class="ad__house" href="{href}"><span class="ad__house-brand">getmcpindex</span>'
            f'<span class="ad__house-title">{title}</span><span class="ad__house-cta">{cta}</span></a>{unit}</div></aside>')


def feed(rows, env=None):
    """Join list rows, with one in-feed slot after every FEED_EVERY rows (never after the last row).
    Only for newest-first lists: never inside a ranking, search result or install list."""
    rows = list(rows)
    if not enabled(env):
        return "".join(rows)
    s = slot("feed", env)
    out = []
    for i, r in enumerate(rows, 1):
        out.append(r)
        if i % FEED_EVERY == 0 and i < len(rows):
            out.append(s)
    return "".join(out)


def script(env=None):
    if not enabled(env):
        return ""
    return f'<script src="/advertising.js" defer data-host="{HOST}" data-client="{CLIENT}"><\/script>'
