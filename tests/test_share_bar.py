"""Dec 8 2026 sweep (Niko): share bar on every server page, VS Code install, one-click Cursor/VS Code,
a maintainer/report line, and category pages that lead with the most used servers."""
import json, re, tempfile, pathlib, unittest
import build_data, hubs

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


class DetailPageBytes(unittest.TestCase):
    """The share bar, report line, VS Code tab and one-click buttons are built by site.js. Server pages are
    packed against one shared deflate dictionary that cannot reach the bottom of a page, so the same
    markup rendered server-side cost ~650 B per page: a Dec 4 capture went from 151 MB to 208 MB of
    pages.bin and failed the function budget (227 MB > 220 MB)."""

    def test_server_html_carries_none_of_the_client_built_parts(self):
        page = render([srv('io.github.acme/one', 'One', 10)])['io-github-acme-one']
        self.assertIn('id="faq"', page)
        self.assertIn('class="d-meta"', page)
        self.assertIn('<script src="/site.js" defer>', page)
        for marker in ('data-share', 'oneclick', 'code --add-mcp', 'share-bar'):
            self.assertNotIn(marker, page)

    def test_six_install_tabs_on_phones(self):
        # VS Code is added after Cursor by site.js; Windsurf and Claude Desktop hide on phones so 6 tabs fill 2 rows of 3
        page = render([srv('io.github.acme/one', 'One')])['io-github-acme-one']
        self.assertIn('class="qtab hide-m" data-qtab="5">Windsurf<', page)
        self.assertIn('class="qtab hide-m" data-qtab="6">Claude Desktop<', page)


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
