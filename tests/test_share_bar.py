"""Dec 8 2026 sweep (Niko): share bar on every server page, VS Code install, one-click Cursor/VS Code,
a maintainer/report line, and category pages that lead with the most used servers."""
import json, re, tempfile, pathlib, unittest
import build_data, hubs

NETWORKS = ("native", "copy", "x", "linkedin", "reddit", "hn", "facebook", "email")


def srv(name, title, npm=None, cat='Browser Automation', **kw):
    row = {'name': name, 'title': title, 'description': f'{title} does a thing', 'transport': 'Local',
           'updated_at': '2026-12-01T00:00:00Z', 'slug': re.sub('[^a-z0-9]+', '-', name.lower()).strip('-'),
           'category': cat, 'npm_weekly': npm, 'version': '1.0.0', 'registries': ['npm'], 'index_tier': True,
           'packages': [{'registryType': 'npm', 'identifier': '@acme/' + title.lower().replace(' ', '-'), 'transport': {'type': 'stdio'}}]}
    row.update(kw)
    return row


def render(rows):
    pages = {}
    build_data.generate_details({'servers': rows, 'generated_date': '2026-12-01'}, page_sink=lambda s, b: pages.__setitem__(s, b.decode()), force_index=True)
    return pages


def share_bar(page):
    m = re.search(r'<section class="d-card share-bar".*?</section>', page, re.S)
    return m.group(0) if m else ""


class ShareBar(unittest.TestCase):
    def test_every_server_page_has_the_share_bar_after_the_faq(self):
        page = render([srv('io.github.acme/one', 'One', 10)])['io-github-acme-one']
        bar = share_bar(page)
        self.assertTrue(bar, "no share bar")
        for n in NETWORKS:
            self.assertIn(f'data-share="{n}"', bar)
        self.assertLess(page.index('id="faq"'), page.index('share-bar'))
        self.assertLess(page.index('share-bar'), page.index('class="d-meta"'))
        self.assertIn('role="status"', bar)  # copy-link toast is announced

    def test_native_share_starts_hidden_and_buttons_have_labels(self):
        bar = share_bar(render([srv('io.github.acme/one', 'One')])['io-github-acme-one'])
        self.assertRegex(bar, r'<button[^>]*data-share="native"[^>]*hidden')
        for b in re.findall(r'<button[^>]*data-share="[^"]+"[^>]*>', bar):
            self.assertIn('aria-label="', b)

    def test_share_markup_is_identical_on_every_page(self):
        # the packed detail pages are deflated against one shared page: identical markup costs ~0 bytes
        pages = render([srv('io.github.acme/one', 'One'), srv('com.beta/two', 'Two Server')])
        self.assertEqual(share_bar(pages['io-github-acme-one']), share_bar(pages['com-beta-two']))

    def test_report_and_maintainer_links(self):
        bar = share_bar(render([srv('io.github.acme/one', 'One')])['io-github-acme-one'])
        self.assertIn('data-report', bar)
        self.assertIn('mailto:contact@kymatalabs.com', bar)
        self.assertIn('https://modelcontextprotocol.io/registry', bar)


class VSCodeInstall(unittest.TestCase):
    def test_local_package_gets_a_vscode_add_mcp_line(self):
        b = dict(build_data.client_setup(srv('io.github.acme/one', 'One'))['blocks'])
        line = b['VS Code']
        self.assertTrue(line.startswith("code --add-mcp '") and line.endswith("'"))
        self.assertEqual(json.loads(line[len("code --add-mcp '"):-1]), {'name': 'one', 'command': 'npx', 'args': ['-y', '@acme/one']})

    def test_remote_gets_type_http_and_required_headers(self):
        b = dict(build_data.client_setup({'name': 'com.acme/api', 'remotes': [{'type': 'streamable-http', 'url': 'https://mcp.acme.com/mcp', 'headers': [{'name': 'X-Api-Key', 'isRequired': True}]}]})['blocks'])
        cfg = json.loads(b['VS Code'][len("code --add-mcp '"):-1])
        self.assertEqual(cfg, {'name': 'acme', 'type': 'http', 'url': 'https://mcp.acme.com/mcp', 'headers': {'X-Api-Key': '<X-Api-Key>'}})

    def test_quick_install_has_vscode_tab_and_one_click_row(self):
        page = render([srv('io.github.acme/one', 'One')])['io-github-acme-one']
        start = page.index('id="install"')
        quick = page[start:page.index('</section>', start)]
        self.assertIn('>VS Code</button>', quick)
        self.assertRegex(quick, r'<div class="oneclick" hidden>')
        self.assertIn('data-oneclick="cursor"', quick)
        self.assertIn('data-oneclick="vscode"', quick)


class CategoryMostUsed(unittest.TestCase):
    def test_category_page_leads_with_most_used(self):
        rows = [srv(f'io.github.n/new-{i}', f'New {i}') for i in range(6)] + [srv('io.github.microsoft/playwright-mcp', 'Playwright MCP', 9_000_000), srv('io.github.x/mid', 'Mid', 500)]
        with tempfile.TemporaryDirectory() as d:
            hubs.write(d, {'generated_date': '2026-12-01', 'server_count': len(rows), 'servers': rows, 'extended': []})
            page = (pathlib.Path(d) / 'category' / 'browser-automation' / 'index.html').read_text()
        self.assertIn('id="most-used"', page)
        self.assertLess(page.index('id="most-used"'), page.index('id="recent"'))
        top = page[page.index('id="most-used"'):page.index('id="recent"')]
        self.assertLess(top.index('Playwright MCP'), top.index('>Mid<'))
        self.assertNotIn('New 0', top)  # no weekly installs -> not "most used"


if __name__ == '__main__':
    unittest.main()
