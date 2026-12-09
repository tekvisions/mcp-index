import json, unittest
from build_data import client_setup


def pkg(rt='npm', ident='@acme/mcp', **kw):
    return dict({'registryType': rt, 'identifier': ident, 'transport': {'type': 'stdio'}}, **kw)


class ClientSetup(unittest.TestCase):
    def test_npm_stdio_with_required_secret_env(self):
        r = client_setup({'name': 'io.github.acme/Acme-MCP', 'packages': [pkg(environmentVariables=[
            {'name': 'ACME_KEY', 'isRequired': True, 'isSecret': True}, {'name': 'ACME_URL'}, {'name': 'bad name', 'isRequired': True}])]})
        cc = dict(r['blocks'])['Claude Code']
        self.assertEqual(cc, 'claude mcp add --transport stdio --env ACME_KEY=<ACME_KEY> acme-mcp -- npx -y @acme/mcp')
        cfg = json.loads(dict(r['blocks'])['Claude Desktop / Cursor (mcpServers JSON)'])
        self.assertEqual(cfg, {'mcpServers': {'acme-mcp': {'command': 'npx', 'args': ['-y', '@acme/mcp'], 'env': {'ACME_KEY': '<ACME_KEY>'}}}})

    def test_oci_passes_required_env_through(self):
        r = client_setup({'name': 'com.x/db', 'packages': [pkg('oci', 'ghcr.io/x/db:1.0', environmentVariables=[{'name': 'DB_URL', 'isRequired': True}])]})
        self.assertEqual(json.loads(r['blocks'][1][1])['mcpServers']['db']['args'], ['run', '-i', '--rm', '-e', 'DB_URL', 'ghcr.io/x/db:1.0'])

    def test_unsafe_or_incomplete_declarations_produce_no_snippet(self):
        self.assertIsNone(client_setup({'name': 'a/b', 'packages': [pkg(ident='--evil; rm -rf /')]}))
        self.assertIsNone(client_setup({'name': 'a/b', 'remotes': [{'type': 'streamable-http', 'url': 'https://{tenant}.example.com/mcp'}]}))
        self.assertIsNone(client_setup({'name': 'a/b', 'remotes': [{'type': 'streamable-http', 'url': 'http://plain.example.com/mcp'}]}))
        self.assertIsNone(client_setup({'name': 'a/b', 'packages': [pkg('cargo', 'x')]}))
        blocked = client_setup({'name': 'a/b', 'packages': [pkg(packageArguments=[{'type': 'positional', 'isRequired': True}])]})
        self.assertIn('required command-line arguments', blocked['blocked']); self.assertNotIn('blocks', blocked)

    def test_remote_with_required_header(self):
        r = client_setup({'name': 'com.acme/api', 'remotes': [{'type': 'sse', 'url': 'https://mcp.acme.com/sse', 'headers': [
            {'name': 'Authorization', 'isRequired': True, 'isSecret': True}, {'name': 'X-Opt'}]}]})
        self.assertEqual(r['blocks'][0][1], 'claude mcp add --transport sse acme https://mcp.acme.com/sse --header "Authorization: <Authorization>"')
        self.assertEqual(json.loads(r['blocks'][1][1]), {'mcpServers': {'acme': {'url': 'https://mcp.acme.com/sse', 'headers': {'Authorization': '<Authorization>'}}}})


if __name__ == '__main__':
    unittest.main()


class MoreClients(unittest.TestCase):
    def blocks(self, server):
        return dict(client_setup(server)['blocks'])

    def test_local_package_covers_documented_clients(self):
        b = self.blocks({'name': 'io.github.acme/acme-mcp', 'packages': [pkg(environmentVariables=[{'name': 'ACME_KEY', 'isRequired': True, 'isSecret': True}])]})
        self.assertEqual(list(b)[:2], ['Claude Code', 'Claude Desktop / Cursor (mcpServers JSON)'])
        self.assertEqual(b['Codex CLI'], 'codex mcp add acme-mcp --env ACME_KEY=<ACME_KEY> -- npx -y @acme/mcp')
        self.assertEqual(b['Codex (~/.codex/config.toml)'], '[mcp_servers.acme-mcp]\ncommand = "npx"\nargs = ["-y", "@acme/mcp"]\n\n[mcp_servers.acme-mcp.env]\nACME_KEY = "<ACME_KEY>"')
        self.assertEqual(b['Gemini CLI'], 'gemini mcp add -e ACME_KEY=<ACME_KEY> acme-mcp npx -y @acme/mcp')
        self.assertEqual(b['OpenCode'], 'opencode mcp add acme-mcp --env ACME_KEY=<ACME_KEY> -- npx -y @acme/mcp')
        self.assertEqual(json.loads(b['OpenCode (opencode.json)']), {'mcp': {'acme-mcp': {'type': 'local', 'command': ['npx', '-y', '@acme/mcp'], 'environment': {'ACME_KEY': '<ACME_KEY>'}}}})
        self.assertIn('Settings → MCP servers → Add server', b['ChatGPT'])
        self.assertIn('STDIO', b['ChatGPT']); self.assertIn('npx -y @acme/mcp', b['ChatGPT'])

    def test_remote_covers_documented_clients_with_header_placeholders(self):
        b = self.blocks({'name': 'com.acme/api', 'remotes': [{'type': 'streamable-http', 'url': 'https://mcp.acme.com/mcp', 'headers': [{'name': 'X-Api-Key', 'isRequired': True, 'isSecret': True}]}]})
        self.assertEqual(b['Codex (~/.codex/config.toml)'], '[mcp_servers.acme]\nurl = "https://mcp.acme.com/mcp"\nenv_http_headers = { "X-Api-Key" = "X_API_KEY" }')
        self.assertEqual(b['Gemini CLI'], 'gemini mcp add --transport http --header "X-Api-Key: <X-Api-Key>" acme https://mcp.acme.com/mcp')
        self.assertEqual(json.loads(b['OpenCode (opencode.json)']), {'mcp': {'acme': {'type': 'remote', 'url': 'https://mcp.acme.com/mcp', 'headers': {'X-Api-Key': '<X-Api-Key>'}}}})
        self.assertIn('Streamable HTTP', b['ChatGPT']); self.assertIn('https://mcp.acme.com/mcp', b['ChatGPT'])
        self.assertNotIn('Codex CLI', b)  # codex mcp add documents stdio servers only

    def test_sse_remote_skips_clients_without_documented_sse(self):
        b = self.blocks({'name': 'com.acme/api', 'remotes': [{'type': 'sse', 'url': 'https://mcp.acme.com/sse'}]})
        self.assertIn('Gemini CLI', b); self.assertEqual(b['Gemini CLI'], 'gemini mcp add --transport sse acme https://mcp.acme.com/sse')
        for name in ('Codex (~/.codex/config.toml)', 'OpenCode (opencode.json)', 'ChatGPT'):
            self.assertNotIn(name, b)


class TabsMarkup(unittest.TestCase):
    def test_server_page_renders_accessible_tabs_with_every_panel_in_html(self):
        import re as _re
        from build_data import generate_details
        server = {'name': 'io.github.acme/acme-mcp', 'title': 'Acme', 'transport': 'Local', 'registries': ['npm'],
                  'packages': [pkg(environmentVariables=[{'name': 'ACME_KEY', 'isRequired': True, 'isSecret': True}])], 'pkg_ids': {'npm': '@acme/mcp'}}
        seen = {}
        generate_details({'servers': [server]}, None, set(), page_sink=lambda slug, body: seen.setdefault(slug, body.decode()))
        page = next(iter(seen.values()))
        tabs = _re.findall(r'<button[^>]*role="tab"[^>]*>([^<]+)</button>', page)
        self.assertEqual(tabs, ['Claude Code', 'Claude Desktop / Cursor', 'Codex', 'Gemini CLI', 'OpenCode', 'ChatGPT', 'VS Code'])
        self.assertEqual(page.count('role="tabpanel"'), 7)
        self.assertEqual(page.count('aria-selected="true"'), 1)
        self.assertRegex(page.split('</head>')[0], r"classList\.add\(['\"]js['\"]\)")
        self.assertIn('codex mcp add acme-mcp', page)  # non-default panels are still in the HTML
        self.assertNotIn(' hidden', page[page.index('id="setup"'):page.index('</section>', page.index('id="setup"'))])
