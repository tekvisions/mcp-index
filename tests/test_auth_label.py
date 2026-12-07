"""A server page must never say "No auth" without evidence.

Regression: io.github.heuv-technologies/graviola is a remote whose registry record declares no
headers, but whose description says "OAuth or API-key access" and whose endpoint answers 401 with a
Bearer challenge. The page said "No auth" because an empty header list was read as "none".
"""
import unittest

import build_data
import guides
import intent_pages
from build_data import auth_label

GRAVIOLA = {
    "name": "io.github.heuv-technologies/graviola", "title": "Graviola", "slug": "io-github-heuv-technologies-graviola",
    "description": "People search MCP for recruiting and B2B sales; OAuth or API-key access, contact data and outreach.",
    "transport": "Remote", "version": "1.9.88",
    "remotes": [{"type": "streamable-http", "url": "https://mcp.graviola.dev/api/mcp"}],
}


def remote(desc="Hosted thing", **kw):
    return dict({"name": "com.acme/api", "description": desc, "transport": "Remote",
                 "remotes": [{"type": "streamable-http", "url": "https://mcp.acme.com/mcp"}]}, **kw)


def local(desc="Local thing", env=None):
    pkg = {"registryType": "npm", "identifier": "@acme/mcp", "transport": {"type": "stdio"}}
    if env is not None:
        pkg["environmentVariables"] = env
    return {"name": "com.acme/local", "description": desc, "transport": "Local", "packages": [pkg]}


def label(server):
    return auth_label(server, build_data.client_setup(server))


class AuthLabel(unittest.TestCase):
    def test_graviola_is_oauth_or_api_key_not_no_auth(self):
        self.assertEqual(label(GRAVIOLA), "OAuth or API key")

    def test_description_evidence_single_method(self):
        self.assertEqual(label(remote("Hosted CRM. Requires OAuth sign-in.")), "OAuth")
        self.assertEqual(label(remote("Search API, API key required.")), "API key")

    def test_managing_keys_is_not_needing_one(self):
        self.assertEqual(label(remote("Manage projects, API keys, models, routes and usage.")), "Not declared")
        self.assertEqual(label(remote("Needs a Nodecode API key. Hosted.")), "API key")
        self.assertEqual(label(remote("Hosted tools. Sign in with Chatedly (OAuth) or use an API key.")), "OAuth or API key")

    def test_negated_or_optional_mentions_are_not_evidence(self):
        for d in ("Free hosted tools, no API key needed.", "Works without OAuth or API key.",
                  "Public data. API key optional.", "No signup, no API keys.", "Needs no API key."):
            self.assertEqual(label(remote(d)), "Not declared", d)

    def test_remote_with_no_declaration_is_not_declared_never_no_auth(self):
        self.assertEqual(label(remote("Hosted docs search.")), "Not declared")

    def test_declared_fields_still_win(self):
        r = remote("Hosted", remotes=[{"type": "sse", "url": "https://mcp.acme.com/sse",
                                       "headers": [{"name": "X-Api-Key", "isRequired": True, "isSecret": True}]}])
        self.assertEqual(label(r), "Auth header")
        r = remote("Hosted", remotes=[{"type": "sse", "url": "https://mcp.acme.com/sse", "headers": [{"name": "X-Opt"}]}])
        self.assertEqual(label(r), "Auth header")
        self.assertEqual(label(local(env=[{"name": "ACME_KEY", "isRequired": True, "isSecret": True}])), "API key")

    def test_local_stdio_without_declared_env_is_still_no_auth(self):
        self.assertEqual(label(local()), "No auth")

    def test_local_description_does_not_override_declarations(self):
        self.assertEqual(label(local("Tools for debugging OAuth flows and API keys")), "No auth")

    def test_no_setup_is_not_declared(self):
        s = remote(remotes=[{"type": "streamable-http", "url": "https://{tenant}.acme.com/mcp"}])
        self.assertEqual(label(s), "Not declared")
        self.assertEqual(auth_label(s, None), "Not declared")


class Surfaces(unittest.TestCase):
    def test_badge_and_trust_row_for_graviola(self):
        setup = build_data.client_setup(GRAVIOLA)
        html = build_data._access_badges(GRAVIOLA["name"], "Remote", setup, GRAVIOLA)
        self.assertNotIn("No auth", html)
        self.assertIn("OAuth or API key", html)
        html = build_data._access_badges("com.acme/api", "Remote", build_data.client_setup(remote()), remote())
        self.assertNotIn("No auth", html)
        self.assertIn("Auth not declared", html)

    def test_badge_keeps_no_auth_for_plain_local(self):
        html = build_data._access_badges("com.acme/local", "Local", build_data.client_setup(local()), local())
        self.assertIn("No auth", html)

    def test_free_guide_excludes_servers_whose_description_declares_auth(self):
        self.assertTrue(build_data.text_auth_methods(GRAVIOLA))
        self.assertFalse(build_data.text_auth_methods(remote("Hosted docs search.")))


class RenderedPage(unittest.TestCase):
    def test_detail_page_shows_oauth_or_api_key_for_graviola(self):
        import copy
        from tests.test_concept_d_bodies import _data
        data = _data()
        g = copy.deepcopy(GRAVIOLA)
        g.update(category="Commerce & Sales", updated_at="2026-12-04T00:00:00Z", npm_weekly=1, npm_fetched="2026-12-02")
        data["servers"].append(g); data["server_count"] = 3
        build_data.mark_index_tier(data["servers"])
        pages = {}
        build_data.generate_details(data, page_sink=lambda slug, body: pages.__setitem__(slug, body.decode()))
        page = pages[GRAVIOLA["slug"]]
        self.assertNotIn("No auth", page)
        self.assertIn("<dt>Auth</dt><dd>OAuth or API key</dd>", page)
        self.assertIn("OAuth or API key</span>", page)

    def test_corrections_log_records_the_fix(self):
        import trust_pages
        self.assertTrue(any(d == "2026-12-07" and "No auth" in what for d, what, _ in trust_pages.CORRECTIONS))


if __name__ == "__main__":
    unittest.main()
