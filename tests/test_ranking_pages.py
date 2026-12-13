import html, json, pathlib, re, tempfile, unittest
import ranking_pages, shell, release_pipeline

SITE = 'https://getmcpindex.com'


def srv(i, stars=None, npm=None, new=False, repo=None, title=None, desc=None, published='2026-11-01T00:00:00Z'):
    x = {'name': f'io.github.acme/s{i}', 'title': title or f'Server {i}', 'description': desc or f'Does useful thing number {i} for agents',
         'transport': 'Remote' if i % 2 else 'Local', 'updated_at': '2026-12-12T10:00:00Z', 'published_at': published,
         'slug': f'io-github-acme-s{i}', 'category': 'Developer Tools', 'is_new': new,
         'repository': repo if repo is not None else f'https://github.com/acme/s{i}'}
    if stars is not None:
        x['github'] = {'stars': stars, 'fetched': '2026-12-13'}
    if npm is not None:
        x['npm_weekly'] = npm; x['npm_fetched'] = '2026-12-12'
    return x


def data(rows, ext=()):
    return {'generated_date': '2026-12-13', 'generated_at': '2026-12-13T19:00:00Z', 'server_count': len(rows), 'servers': list(rows),
            'extended': list(ext), 'new_this_week': sum(1 for x in rows if x.get('is_new')), 'registry_records': 5000,
            'deleted_count': 1, 'deprecated_count': 2, 'outside_window_count': 3}


def graph(page):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)<\/script>', page).group(1))


def faq_matches(test, page):
    g = graph(page)
    faq = next(x for x in g if x['@type'] == 'FAQPage')
    shown = [html.unescape(q) for q in re.findall(r'<h3 class="faq-q">(.*?)</h3>', page)]
    test.assertEqual([q['name'] for q in faq['mainEntity']], shown)
    for q in faq['mainEntity']:
        test.assertIn(html.escape(q['acceptedAnswer']['text'], quote=True), page)


PAGES = ('top-mcp-servers/', 'new-mcp-servers/', 'mcp-clients/', 'model-context-protocol/', 'what-is-webmcp/')


class RankingPages(unittest.TestCase):
    def build(self, rows, ext=()):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        urls = ranking_pages.write(d.name, data(rows, ext))
        return pathlib.Path(d.name), urls

    def test_writes_every_page_with_canonical_breadcrumb_itemlist_faq_and_date(self):
        rows = [srv(i, stars=1000 - i, npm=50 * i, new=i < 3) for i in range(1, 8)]
        root, urls = self.build(rows)
        self.assertEqual([u for u, _ in urls], [f'{SITE}/{p}' for p in PAGES])
        self.assertTrue(all(day == '2026-12-13' for _, day in urls))
        for p in PAGES:
            page = (root / p / 'index.html').read_text()
            self.assertIn(f'<link rel="canonical" href="{SITE}/{p}">', page)
            types = [x['@type'] for x in graph(page)]
            self.assertEqual(types[0], 'BreadcrumbList', p)
            self.assertIn('FAQPage', types, p); self.assertIn('ItemList', types, p)
            faq_matches(self, page)
            self.assertIn('<time datetime="2026-12-13', page, p)
            self.assertNotIn('noindex', page)
            self.assertNotIn('\u2014', page, p)  # no em dashes in copy
            title = html.unescape(re.search('<title>(.*?)</title>', page).group(1))
            desc = html.unescape(re.search('name="description" content="(.*?)"', page).group(1))
            self.assertLessEqual(len(title), 60, title); self.assertTrue(120 <= len(desc) <= 160, desc)
            self.assertEqual(page.count('<h1>') + page.count('<h1 '), 1, p)

    def test_top_100_ranks_by_repository_stars_once_per_repo_and_never_invents_counts(self):
        rows = [srv(i, stars=10 * i) for i in range(1, 121)] + [srv(500, stars=None), srv(501, stars=9999, repo='https://github.com/acme/s120')]
        root, _ = self.build(rows)
        page = (root / 'top-mcp-servers/index.html').read_text()
        items = next(x for x in graph(page) if x['@type'] == 'ItemList')['itemListElement']
        self.assertEqual(len(items), 100)
        self.assertEqual([x['position'] for x in items], list(range(1, 101)))
        self.assertEqual(len({x['url'] for x in items}), 100)
        self.assertNotIn('/s/io-github-acme-s500', page)  # no stars, no rank
        body = page.split('<tbody>')[1].split('</tbody>')[0]
        self.assertEqual(body.count('<tr>'), 100)
        self.assertIn('<td class="num">9,999</td>', body.split('</tr>')[0])
        self.assertEqual(('/s/io-github-acme-s120"' in body) + ('/s/io-github-acme-s501"' in body), 1)  # one rank per repository
        self.assertIn('No npm count', body)
        answer = re.search(r'<p class="d-desc" id="answer"[^>]*><strong>(.*?)</strong></p>', page).group(1)
        self.assertIn('As of', answer); self.assertIn('GitHub stars', answer)

    def test_new_page_lists_only_servers_first_published_in_the_last_7_days_ranked_by_stars(self):
        rows = [srv(1, stars=5, new=True, published='2026-12-13T01:00:00Z'), srv(2, stars=50, new=True, published='2026-12-10T01:00:00Z'),
                srv(3, new=True, published='2026-12-12T01:00:00Z'), srv(4, stars=9000, new=False)]
        root, _ = self.build(rows)
        page = (root / 'new-mcp-servers/index.html').read_text()
        items = next(x for x in graph(page) if x['@type'] == 'ItemList')['itemListElement']
        self.assertEqual([x['url'] for x in items], [f'{SITE}/s/io-github-acme-s2', f'{SITE}/s/io-github-acme-s1', f'{SITE}/s/io-github-acme-s3'])
        self.assertNotIn('/s/io-github-acme-s4', page)
        self.assertIn('1 was first published on Dec 13, 2026', page)

    def test_new_page_says_so_when_nothing_is_new(self):
        root, _ = self.build([srv(1, stars=3)])
        page = (root / 'new-mcp-servers/index.html').read_text()
        self.assertIn('No server in this snapshot was first published in the last 7 days', page)

    def test_explainers_cite_primary_sources(self):
        root, _ = self.build([srv(i, stars=i, title='Browser ' + str(i), desc='Automate a Chrome browser for agents') for i in range(1, 4)])
        mcp = (root / 'model-context-protocol/index.html').read_text()
        for src in ('https://modelcontextprotocol.io/specification/', 'https://www.anthropic.com/news/model-context-protocol', 'https://registry.modelcontextprotocol.io/'):
            self.assertIn(src, mcp)
        web = (root / 'what-is-webmcp/index.html').read_text()
        self.assertIn('https://github.com/webmachinelearning/webmcp', web)
        self.assertIn('navigator.modelContext', web)
        clients = (root / 'mcp-clients/index.html').read_text()
        for g in ('/guides/add-mcp-server-to-claude-code/', '/guides/add-mcp-server-to-cursor/', '/guides/add-mcp-server-to-codex/'):
            self.assertIn(g, clients)

    def test_footer_and_routes_link_every_new_page(self):
        foot = shell.footer(2026)
        for p in PAGES:
            self.assertIn(f'href="/{p}"', foot)
        src = pathlib.Path(release_pipeline.__file__).read_text()
        self.assertIn('ranking_pages.write(static,data)', src)
        for p in PAGES:
            self.assertIn(p.strip('/'), src)

    def test_header_nav_links_the_top_100(self):
        self.assertIn('href="/top-mcp-servers/"', shell.header(''))


if __name__ == '__main__':
    unittest.main()
