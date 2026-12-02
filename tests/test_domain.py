import pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCES = ["build_data.py", "hubs.py", "render_catalog.py", "release_pipeline.py", "verify_release.py",
           "publish_release.py", "indexnow_release.py", "guides.py", "app.js", "index.source.html", "ai_page.py", "ai.txt", "shell.py", "site.js"]


def test_sources_use_the_new_canonical_host():
    for name in SOURCES:
        # the 308 redirect list is the one place the old host must be named
        text = "\n".join(l for l in (ROOT / name).read_text().splitlines() if not l.startswith("OLD_HOSTS="))
        assert "mcp.kymatalabs.com" not in text, name


def test_site_constants_point_at_getmcpindex():
    import build_data, hubs, release_pipeline, indexnow_release
    assert build_data.SITE == hubs.SITE == release_pipeline.SITE == "https://getmcpindex.com"
    assert indexnow_release.HOST == "getmcpindex.com"
