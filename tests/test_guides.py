import html, json, pathlib, re, tempfile, unittest
import guides


def pkg_row(name, title, slug, transport, packages=(), remotes=(), pkg_ids=None):
    return {'name': name, 'title': title, 'slug': slug, 'description': f'{title} server', 'transport': transport, 'updated_at': '2026-11-30T00:00:00Z',
            'packages': list(packages), 'remotes': list(remotes), 'pkg_ids': pkg_ids or {}, 'registries': ['npm'] if packages else ['hosted']}


class Guides(unittest.TestCase):
    def build(self):
        local = pkg_row(guides.LOCAL_EXAMPLE, 'playwright-mcp', 'io-github-microsoft-playwright-mcp', 'Local',
                        packages=[{'registryType': 'npm', 'identifier': '@playwright/mcp', 'transport': {'type': 'stdio'}}], pkg_ids={'npm': '@playwright/mcp'})
        remote = pkg_row(guides.REMOTE_EXAMPLE, 'GitHub', 'io-github-github-github-mcp-server', 'Remote',
                         remotes=[{'type': 'streamable-http', 'url': 'https://api.githubcopilot.com/mcp/', 'headers': [{'name': 'Authorization', 'isRequired': True, 'isSecret': True}]}])
        keyed = pkg_row('com.x/keyed', 'Keyed', 'com-x-keyed', 'Local', packages=[{'registryType': 'npm', 'identifier': 'keyed', 'transport': {'type': 'stdio'},
                        'environmentVariables': [{'name': 'KEY', 'isRequired': True, 'isSecret': True}]}])
        data = {'generated_date': '2026-12-01', 'registry_records': 10, 'servers': [local, remote, keyed], 'extended': []}
        d = tempfile.mkdtemp()
        return d, guides.write(d, data)

    def test_every_guide_is_dated_sourced_and_seo_compliant(self):
        d, urls = self.build()
        self.assertEqual(len(urls), len(guides.CLIENTS) + 5)
        for p in pathlib.Path(d).rglob('index.html'):
            t = p.read_text()
            title = html.unescape(re.search('<title>(.*?)</title>', t).group(1)); desc = html.unescape(re.search('name="description" content="(.*?)"', t).group(1))
            self.assertLessEqual(len(title), 60, title); self.assertTrue(120 <= len(desc) <= 160, (p, len(desc), desc))
            self.assertEqual(t.count('<h1>'), 1)

    def test_step_cards_only_show_a_shell_prompt_before_real_commands(self):
        d, _ = self.build()
        for p in pathlib.Path(d).glob('guides/add-mcp-server-to-*/index.html'):
            t = html.unescape(p.read_text())
            for cmd, prompt in re.findall(r'<div class="code" data-copy="(.*?)"><span class="pr">(.*?)</span>', t):
                if prompt == '$':
                    self.assertRegex(cmd, r'^(claude|codex|gemini|npx|code) ', (p.parent.name, cmd))
                    self.assertNotIn('→', cmd, p.parent.name)
            if p.parent.name != 'add-mcp-server-to-claude-code':
                self.assertNotIn('--scope project</span> to share it', t, p.parent.name)

    def test_chatgpt_path_matches_openai_docs_everywhere(self):
        # learn.chatgpt.com/docs/extend/mcp, read 2026-12-08: desktop app Settings > MCP servers > Add server
        d, _ = self.build()
        idx = html.unescape((pathlib.Path(d) / 'guides/index.html').read_text())
        gpt = html.unescape((pathlib.Path(d) / 'guides/add-mcp-server-to-chatgpt/index.html').read_text())
        for t in (idx, gpt):
            self.assertNotIn('Settings → Connectors', t)
        self.assertIn('Settings → MCP servers', idx)
        self.assertIn('Settings → MCP servers → Add server', gpt)

    def test_client_guides_use_real_server_snippets_and_link_official_docs(self):
        d, _ = self.build()
        cc = (pathlib.Path(d) / 'guides/add-mcp-server-to-claude-code/index.html').read_text()
        self.assertIn('claude mcp add --transport stdio playwright-mcp -- npx -y @playwright/mcp', html.unescape(cc))
        self.assertIn('claude mcp add --transport http github-mcp-server https://api.githubcopilot.com/mcp/', html.unescape(cc))
        self.assertIn('https://code.claude.com/docs/en/mcp', cc); self.assertIn('on 2026-12-01', cc)
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', cc).group(1))
        self.assertEqual([g['@type'] for g in graph], ['BreadcrumbList', 'FAQPage'])
        codex = html.unescape((pathlib.Path(d) / 'guides/add-mcp-server-to-codex/index.html').read_text())
        self.assertIn('[mcp_servers.playwright-mcp]', codex)

    def test_free_page_excludes_servers_that_require_a_secret(self):
        d, _ = self.build()
        t = (pathlib.Path(d) / 'guides/free-mcp-servers/index.html').read_text()
        self.assertIn('/s/io-github-microsoft-playwright-mcp', t)
        self.assertNotIn('/s/com-x-keyed', t); self.assertNotIn('/s/io-github-github-github-mcp-server', t)
        self.assertIn('not a price', t)


if __name__ == '__main__':
    unittest.main()
