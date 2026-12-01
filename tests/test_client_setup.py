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
