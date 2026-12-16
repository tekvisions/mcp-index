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
        # A required argument with no value is a value the user supplies: a <placeholder>, not a blocked page (Augmem report, 2026-12-15).
        filled = client_setup({'name': 'a/b', 'packages': [pkg(packageArguments=[{'type': 'positional', 'isRequired': True}])]})
        self.assertEqual(dict(filled['blocks'])['Claude Code'], 'claude mcp add --transport stdio b -- npx -y @acme/mcp <value>')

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
        self.assertEqual(tabs, ['Claude Code', 'Claude Desktop / Cursor', 'Codex', 'Gemini CLI', 'OpenCode', 'ChatGPT'])
        self.assertEqual(page.count('role="tabpanel"'), 6)
        self.assertEqual(page.count('aria-selected="true"'), 1)
        self.assertRegex(page.split('</head>')[0], r"classList\.add\(['\"]js['\"]\)")
        self.assertIn('codex mcp add acme-mcp', page)  # non-default panels are still in the HTML
        self.assertNotIn(' hidden', page[page.index('id="setup"'):page.index('</section>', page.index('id="setup"'))])


class PackageArguments(unittest.TestCase):
    """server.json packageArguments / runtimeArguments reach every generated command (BrainOS report, 2026-12-13)."""
    BRAINOS = {'name': 'io.github.brainOS-HQ/brain-os', 'packages': [pkg(ident='brain-os', version='0.12.0', packageArguments=[{'type': 'positional', 'value': 'serve'}])]}

    def test_brainos_serve_in_every_block(self):
        from build_data import install_command
        b = dict(client_setup(self.BRAINOS)['blocks'])
        self.assertEqual(b['Claude Code'], 'claude mcp add --transport stdio brain-os -- npx -y brain-os serve')
        self.assertEqual(json.loads(b['Claude Desktop / Cursor (mcpServers JSON)'])['mcpServers']['brain-os'], {'command': 'npx', 'args': ['-y', 'brain-os', 'serve']})
        self.assertEqual(b['Codex CLI'], 'codex mcp add brain-os -- npx -y brain-os serve')
        self.assertEqual(b['Codex (~/.codex/config.toml)'], '[mcp_servers.brain-os]\ncommand = "npx"\nargs = ["-y", "brain-os", "serve"]')
        self.assertEqual(b['Gemini CLI'], 'gemini mcp add brain-os npx -y brain-os serve')
        self.assertEqual(b['OpenCode'], 'opencode mcp add brain-os -- npx -y brain-os serve')
        self.assertEqual(json.loads(b['OpenCode (opencode.json)'])['mcp']['brain-os']['command'], ['npx', '-y', 'brain-os', 'serve'])
        self.assertIn('Command: npx -y brain-os serve\n', b['ChatGPT'])
        self.assertEqual(install_command(self.BRAINOS), 'claude mcp add --transport stdio brain-os -- npx -y brain-os serve')

    def test_named_default_and_runtime_arguments(self):
        r = client_setup({'name': 'com.x/db', 'packages': [pkg('oci', 'ghcr.io/x/db:1.0',
            runtimeArguments=[{'type': 'named', 'name': '--network', 'value': 'host'}],
            packageArguments=[{'type': 'positional', 'default': 'stdio'}, {'type': 'named', 'name': '--port', 'value': '8080', 'isRequired': True},
                              {'type': 'named', 'name': '--db', 'description': 'optional, no value'}],
            environmentVariables=[{'name': 'DB_URL', 'isRequired': True}])]})
        self.assertEqual(json.loads(r['blocks'][1][1])['mcpServers']['db']['args'],
                         ['run', '-i', '--rm', '-e', 'DB_URL', '--network', 'host', 'ghcr.io/x/db:1.0', 'stdio', '--port', '8080'])

    def test_npm_runtime_arguments_go_before_the_package(self):
        r = client_setup({'name': 'a/tool', 'packages': [pkg(ident='tool', runtimeArguments=[{'type': 'positional', 'value': '--quiet'}], packageArguments=[{'type': 'positional', 'value': 'mcp'}])]})
        self.assertEqual(dict(r['blocks'])['Claude Code'], 'claude mcp add --transport stdio tool -- npx -y --quiet tool mcp')

    def test_required_without_value_becomes_placeholder_and_unsafe_value_still_blocks(self):
        # Changed 2026-12-16 (Augmem report): required arguments with no fixed value used to block every snippet,
        # which left only a bare one-line command that dropped them. They now render as <placeholders>.
        for a, tail in (({'type': 'named', 'name': '--out', 'isRequired': True}, '--out <out>'),
                        ({'type': 'positional', 'isRequired': True, 'valueHint': 'dir'}, '<dir>'),
                        ({'type': 'named', 'name': '--key', 'value': '{api_key}', 'isRequired': True}, '--key <api_key>')):
            r = client_setup({'name': 'a/b', 'packages': [pkg(packageArguments=[{'type': 'positional', 'value': 'serve'}, a])]})
            self.assertEqual(dict(r['blocks'])['Claude Code'], 'claude mcp add --transport stdio b -- npx -y @acme/mcp serve ' + tail, a)
        for a in ({'type': 'positional', 'value': 'a\nb'}, {'type': 'named', 'name': '--x; y', 'value': '1'}, {'type': 'named', 'name': 'port', 'value': '1'}):
            r = client_setup({'name': 'a/b', 'packages': [pkg(packageArguments=[a])]})
            self.assertIn('cannot be shown safely', r['blocked'], a); self.assertNotIn('blocks', r)

    def test_shell_lines_quote_metacharacters_and_json_keeps_raw_tokens(self):
        r = client_setup({'name': 'a/tool', 'packages': [pkg('pypi', 'tool', runtimeArguments=[{'type': 'named', 'name': '--with', 'value': 'mcp>=1.2,<3'}],
                                                             packageArguments=[{'type': 'positional', 'value': 'serve; rm -rf /'}])]})
        b = dict(r['blocks'])
        self.assertEqual(b['Claude Code'], "claude mcp add --transport stdio tool -- uvx --with 'mcp>=1.2,<3' tool 'serve; rm -rf /'")
        self.assertEqual(json.loads(b['Claude Desktop / Cursor (mcpServers JSON)'])['mcpServers']['tool']['args'], ['--with', 'mcp>=1.2,<3', 'tool', 'serve; rm -rf /'])

    def test_optional_arguments_without_value_change_nothing(self):
        plain = client_setup({'name': 'a/b', 'packages': [pkg()]})
        opt = client_setup({'name': 'a/b', 'packages': [pkg(packageArguments=[{'type': 'named', 'name': '--db'}, {'type': 'positional', 'valueHint': 'path'}])]})
        self.assertEqual(plain, opt)

    def test_server_page_shows_serve_and_declared_node_minimum(self):
        from build_data import generate_details
        server = dict(self.BRAINOS, title='BrainOS', transport='Local', registries=['npm'], pkg_ids={'npm': 'brain-os'})
        seen = {}
        generate_details({'servers': [server]}, None, set(), page_sink=lambda slug, body: seen.setdefault(slug, body.decode()))
        page = next(iter(seen.values()))
        self.assertIn('npx -y brain-os serve', page)
        self.assertIn('Needs Node 20+.', page); self.assertNotIn('Node 18', page)

    def test_skipped_positional_before_a_fixed_one_blocks_instead_of_shifting(self):
        r = client_setup({'name': 'a/b', 'packages': [pkg(packageArguments=[{'type': 'positional', 'valueHint': 'dir'}, {'type': 'positional', 'value': 'serve'}])]})
        self.assertIn('cannot be shown safely', r['blocked'])

    def test_api_catalog_npx_args(self):
        import release_pipeline as rp
        self.assertEqual(rp.npm_args({'pkg_ids': {'npm': 'brain-os'}, 'packages': self.BRAINOS['packages']}), ['brain-os', 'serve'])
        self.assertIsNone(rp.npm_args({'pkg_ids': {'npm': '@acme/mcp'}, 'packages': [pkg()]}))
        self.assertEqual(rp.npm_args({'pkg_ids': {'npm': 'x'}, 'packages': [pkg(ident='x', packageArguments=[{'type': 'named', 'name': '--with', 'value': 'a>=1'}])]}), ['x', '--with', "'a>=1'"])
