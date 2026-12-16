"""Install commands honour server.json runtimeArguments / packageArguments (Augmem report, 2026-12-15).

Template variables resolve to their value/default, required arguments without a value become <placeholders>
instead of blocking, and the one-line card, client blocks and API install lines share one token builder."""
import json, re, unittest
from build_data import client_setup, install_snippet, generate_details

AUGMEM_EXACT = 'docker run -i --rm --mount type=volume,src=augmem-data,dst=/data ghcr.io/augmentation-ai/augmem:0.4.0 --store /data/memory.store'

# packages[] from https://github.com/augmentation-ai/augmem/blob/v0.4.0/server.json (read 2026-12-16)
AUGMEM_PKG = {
    "registryType": "oci", "identifier": "ghcr.io/augmentation-ai/augmem:0.4.0", "runtimeHint": "docker", "transport": {"type": "stdio"},
    "runtimeArguments": [{"type": "named", "name": "--mount", "value": "type=volume,src={volume_name},dst=/data",
                          "description": "Mount a persistent Docker named volume at /data so the store survives container stops and --rm runs.",
                          "isRequired": True, "variables": {"volume_name": {"description": "Docker named volume name for persistent /data storage.",
                                                                            "default": "augmem-data", "isRequired": True}}}],
    "packageArguments": [{"type": "named", "name": "--store", "value": "/data/memory.store",
                          "description": "Path to the local single-file augmem store inside the mounted volume."}]}
AUGMEM = {'name': 'io.github.augmentation-ai/augmem', 'title': 'augmem', 'transport': 'Local', 'registries': ['oci'],
          'pkg_ids': {'oci': AUGMEM_PKG['identifier']}, 'packages': [AUGMEM_PKG]}


def pkg(rt='npm', ident='@acme/mcp', **kw):
    return dict({'registryType': rt, 'identifier': ident, 'transport': {'type': 'stdio'}}, **kw)


def server(p, name='a/tool'):
    return {'name': name, 'title': name.split('/')[-1], 'transport': 'Local', 'registries': [p['registryType']],
            'pkg_ids': {p['registryType']: p['identifier']}, 'packages': [p]}


def page_for(s):
    seen = {}
    generate_details({'servers': [s]}, None, set(), page_sink=lambda slug, body: seen.setdefault(slug, body.decode()))
    return next(iter(seen.values()))


def install_card(page):
    i = page.index('id="install"')
    return page[i:page.index('</section>', i)]


class AugmemManifest(unittest.TestCase):
    def test_every_command_matches_the_publisher_command(self):
        b = dict(client_setup(AUGMEM)['blocks'])
        self.assertEqual(b['Claude Code'], 'claude mcp add --transport stdio augmem -- ' + AUGMEM_EXACT)
        self.assertEqual(json.loads(b['Claude Desktop / Cursor (mcpServers JSON)'])['mcpServers']['augmem']['args'],
                         ['run', '-i', '--rm', '--mount', 'type=volume,src=augmem-data,dst=/data', 'ghcr.io/augmentation-ai/augmem:0.4.0', '--store', '/data/memory.store'])
        self.assertIn('Command: ' + AUGMEM_EXACT + '\n', b['ChatGPT'])
        self.assertEqual(install_snippet(AUGMEM)[2], AUGMEM_EXACT)

    def test_server_page_install_card_has_the_exact_command(self):
        page = page_for(AUGMEM)
        self.assertIn(AUGMEM_EXACT, install_card(page))
        self.assertNotIn('required command-line arguments', page)
        self.assertNotRegex(page, r'docker run -i --rm ghcr\.io/augmentation-ai/augmem:0\.4\.0')


class Placeholders(unittest.TestCase):
    def claude(self, p):
        return dict(client_setup(server(p))['blocks'])['Claude Code']

    def test_variable_without_default_becomes_placeholder(self):
        p = pkg('oci', 'ghcr.io/x/db:1', runtimeArguments=[{'type': 'named', 'name': '--mount', 'value': 'src={vol},dst=/data', 'isRequired': True,
                                                             'variables': {'vol': {'description': 'volume'}}}])
        self.assertEqual(self.claude(p), 'claude mcp add --transport stdio tool -- docker run -i --rm --mount src=<vol>,dst=/data ghcr.io/x/db:1')

    def test_secret_variable_is_never_filled_with_its_default(self):
        p = pkg(packageArguments=[{'type': 'named', 'name': '--token', 'value': '{token}', 'isRequired': True,
                                   'variables': {'token': {'default': 'sk-example', 'isSecret': True}}}])
        self.assertEqual(self.claude(p), 'claude mcp add --transport stdio tool -- npx -y @acme/mcp --token <token>')

    def test_template_without_variables_entry_becomes_placeholder(self):
        p = pkg(packageArguments=[{'type': 'named', 'name': '--key', 'value': '{api_key}', 'isRequired': True}])
        self.assertEqual(self.claude(p), 'claude mcp add --transport stdio tool -- npx -y @acme/mcp --key <api_key>')

    def test_required_arguments_without_value(self):
        p = pkg(packageArguments=[{'type': 'positional', 'value': 'serve'}, {'type': 'positional', 'isRequired': True, 'valueHint': 'dir'},
                                  {'type': 'named', 'name': '--out', 'isRequired': True},
                                  {'type': 'named', 'name': '--verbose', 'isRequired': True, 'format': 'boolean'},
                                  {'type': 'named', 'name': '--db', 'isRequired': True, 'valueHint': 'file path', 'isRepeated': True}])
        self.assertEqual(self.claude(p), 'claude mcp add --transport stdio tool -- npx -y @acme/mcp serve <dir> --out <out> --verbose --db <file_path>')

    def test_optional_template_only_when_it_resolves(self):
        p = pkg(packageArguments=[{'type': 'named', 'name': '--port', 'value': '{port}', 'variables': {'port': {'default': '8080'}}},
                                  {'type': 'named', 'name': '--key', 'value': '{key}'}])
        self.assertEqual(self.claude(p), 'claude mcp add --transport stdio tool -- npx -y @acme/mcp --port 8080')

    def test_value_with_a_required_variable_is_kept_even_when_the_argument_is_optional(self):
        p = pkg('oci', 'ghcr.io/x/lint:3', runtimeArguments=[{'type': 'named', 'name': '-v', 'value': '{project_path}:/work:ro',
                                                               'variables': {'project_path': {'isRequired': True, 'format': 'filepath'}}}])
        self.assertEqual(self.claude(p), 'claude mcp add --transport stdio tool -- docker run -i --rm -v <project_path>:/work:ro ghcr.io/x/lint:3')

    def test_publisher_declared_docker_run_prefix_is_not_doubled(self):
        p = pkg('oci', 'ghcr.io/x/lint:3', environmentVariables=[{'name': 'TOKEN', 'isRequired': True}],
                runtimeArguments=[{'type': 'positional', 'value': v} for v in ('run', '-i', '--rm', '-w', '/work')],
                packageArguments=[{'type': 'positional', 'value': 'mcp'}])
        self.assertEqual(json.loads(dict(client_setup(server(p)))['blocks'][1][1])['mcpServers']['tool']['args'],
                         ['run', '-e', 'TOKEN', '-i', '--rm', '-w', '/work', 'ghcr.io/x/lint:3', 'mcp'])

    def test_placeholders_stay_readable_but_metacharacters_are_quoted(self):
        p = pkg(packageArguments=[{'type': 'named', 'name': '--q', 'value': 'a b {x}', 'isRequired': True}])
        self.assertEqual(self.claude(p), "claude mcp add --transport stdio tool -- npx -y @acme/mcp --q 'a b <x>'")

    def test_placeholder_note_on_the_one_line_card(self):
        p = pkg('oci', 'ghcr.io/x/db:1', transport={'type': 'streamable-http', 'url': 'http://localhost:1/mcp'},
                packageArguments=[{'type': 'positional', 'isRequired': True, 'valueHint': 'dir'}])
        verb, label, line, note = install_snippet(server(p))
        self.assertEqual(line, 'docker run -i --rm ghcr.io/x/db:1 <dir>')
        self.assertIn('placeholders', note)


class UnsafeShowsPublisherNote(unittest.TestCase):
    CASES = ({'type': 'positional', 'value': 'a\nb'}, {'type': 'named', 'name': '--x; y', 'value': '1'},
             {'type': 'named', 'name': 'port', 'value': '1'}, {'type': 'named', 'name': '--json', 'value': '{"a": 1}', 'isRequired': True})

    def test_unsafe_arguments_block_setup_and_the_one_line_card(self):
        for a in self.CASES:
            for rt, ident in (('npm', '@acme/mcp'), ('oci', 'ghcr.io/x/db:1'), ('pypi', 'tool')):
                s = server(pkg(rt, ident, packageArguments=[a]))
                self.assertIn('cannot be shown safely', client_setup(s)['blocked'], a)
                verb, label, line, note = install_snippet(s)
                self.assertIsNone(line, (rt, a)); self.assertIn('cannot be shown safely', note)
                card = install_card(page_for(s))
                self.assertNotIn('data-copy', card); self.assertIn('cannot be shown safely', card)

    def test_nuget_with_arguments_has_no_bare_dnx_line(self):
        s = server(pkg('nuget', 'Acme.Mcp', packageArguments=[{'type': 'positional', 'value': 'serve'}]))
        self.assertIsNone(install_snippet(s)[2])
        self.assertEqual(install_snippet(server(pkg('nuget', 'Acme.Mcp')))[2], 'dnx Acme.Mcp')


class NoBareCommand(unittest.TestCase):
    """A copyable command never drops arguments the chosen package declares."""
    ARGS = [{'type': 'positional', 'value': 'serve'}, {'type': 'named', 'name': '--port', 'value': '{port}', 'isRequired': True},
            {'type': 'positional', 'isRequired': True}, {'type': 'named', 'name': '--x', 'value': '1', 'isRequired': True}]

    def test_invariant_over_registries_transports_and_argument_kinds(self):
        bare = {'npm': 'npx -y {}', 'pypi': 'uvx {}', 'oci': 'docker run -i --rm {}', 'nuget': 'dnx {}'}
        for rt, ident in (('npm', '@acme/mcp'), ('pypi', 'tool'), ('oci', 'ghcr.io/x/db:1'), ('nuget', 'Acme.Mcp')):
            for transport in ({'type': 'stdio'}, {'type': 'streamable-http', 'url': 'http://localhost:9/mcp'}):
                for kind in ('runtimeArguments', 'packageArguments'):
                    for a in self.ARGS:
                        s = server(pkg(rt, ident, transport=transport, **{kind: [a]}))
                        line = install_snippet(s)[2]
                        self.assertNotEqual(line, bare[rt].format(ident), (rt, transport, kind, a))
                        page = page_for(s)
                        self.assertNotIn('data-copy="' + bare[rt].format(ident) + '"', page, (rt, transport, kind, a))


class NonStdioLocalPackage(unittest.TestCase):
    """BlueCat-style OCI image that serves streamable-http on localhost (com.bluecat/integritymcp, 2026-12-16)."""
    IMG = 'quay.io/bluecat/integritymcp@sha256:28096b6c183b2ac88833c20cf3977ca0d6561372a46b7baeb5d9dc3d60a1d812'
    S = server(pkg('oci', IMG, transport={'type': 'streamable-http', 'url': 'http://localhost:9998/mcp'},
                   runtimeArguments=[{'isRequired': True, 'type': 'named', 'name': '-p', 'value': '9998:9998'}],
                   environmentVariables=[{'name': 'BAM_BASE_URL', 'isRequired': True}, {'name': 'BAM_PASSWORD', 'isSecret': True}]),
               name='com.bluecat/integritymcp')

    def test_one_line_card_carries_runtime_arguments_and_required_env(self):
        self.assertIsNone(client_setup(self.S))  # client configs are stdio-only; unchanged
        line = install_snippet(self.S)[2]
        self.assertEqual(line, 'docker run -i --rm -e BAM_BASE_URL -p 9998:9998 ' + self.IMG)
        self.assertIn('data-copy="' + line + '"', install_card(page_for(self.S)))


class ApiInstallLines(unittest.TestCase):
    def test_api_npx_args_use_the_same_tokens(self):
        import release_pipeline as rp
        p = pkg(ident='tool', packageArguments=[{'type': 'named', 'name': '--port', 'value': '{port}', 'isRequired': True, 'variables': {'port': {'default': '7'}}},
                                                {'type': 'positional', 'isRequired': True, 'valueHint': 'dir'}])
        self.assertEqual(rp.npm_args({'pkg_ids': {'npm': 'tool'}, 'packages': [p]}), ['tool', '--port', '7', '<dir>'])
        unsafe = pkg(ident='tool', packageArguments=[{'type': 'named', 'name': 'bad', 'value': '1'}])
        self.assertIsNone(rp.npm_args({'pkg_ids': {'npm': 'tool'}, 'packages': [unsafe]}))


if __name__ == '__main__':
    unittest.main()
