"""Crawl paths into the product hubs: Google had /servers/playwright/ and /best-mcp-servers/ as
"URL is unknown" on 2026-12-08 because no server page and no home link pointed at any product hub."""
import re, unittest
import build_data, hubs, shell


def srv(name, title, desc, transport='Local', npm=None):
    return {'name': name, 'title': title, 'description': desc, 'transport': transport, 'updated_at': '2026-12-01T00:00:00Z',
            'slug': re.sub('[^a-z0-9]+', '-', name.lower()).strip('-'), 'category': 'Browser Automation', 'npm_weekly': npm,
            'version': '1.0.0', 'registries': ['npm']}


def pw_rows(n):
    return [srv(f'io.github.acme/pw-{i}', f'PW {i}', 'Drive a browser with Playwright') for i in range(n)]


class TopicIndex(unittest.TestCase):
    def test_only_hubs_that_get_built_are_linked(self):
        rows = pw_rows(5) + [srv('io.github.x/figma-one', 'Figma one', 'Read Figma files')]
        made, by_name = hubs.topic_index(rows, [])
        slugs = {s for s, _, _ in made}
        self.assertIn('playwright', slugs)
        self.assertNotIn('figma', slugs)  # 1 match < MIN_TOPIC, so /servers/figma/ is not written
        self.assertIn(('playwright', 'Playwright', 5), by_name['io.github.acme/pw-0'])
        self.assertNotIn('io.github.x/figma-one', by_name)

    def test_matches_write_topics_exactly(self):
        import tempfile, pathlib
        rows = pw_rows(6) + [srv(f'io.github.y/gh-{i}', f'GH {i}', 'GitHub issues') for i in range(5)]
        made, _ = hubs.topic_index(rows, [])
        with tempfile.TemporaryDirectory() as d:
            urls = {u for u, _ in hubs.write_topics(d, {'generated_date': '2026-12-01', 'server_count': len(rows), 'servers': rows, 'extended': []})}
        self.assertEqual({f'{hubs.SITE}/servers/{s}/' for s, _, _ in made}, urls - {f'{hubs.SITE}/remote/', f'{hubs.SITE}/servers/'})


class DetailHubLinks(unittest.TestCase):
    def render(self, rows, topics):
        pages = {}
        build_data.generate_details({'servers': rows, 'generated_date': '2026-12-01'}, page_sink=lambda s, b: pages.__setitem__(s, b.decode()), topics=topics)
        return pages

    def test_server_page_links_its_product_hubs(self):
        rows = pw_rows(5)
        _, by_name = hubs.topic_index(rows, [])
        page = self.render(rows, by_name)['io-github-acme-pw-0']
        self.assertIn('<a href="/servers/playwright/"', page)
        self.assertIn('Playwright MCP servers', page)
        self.assertIn('Product hubs', page)

    def test_no_card_without_a_hub(self):
        rows = [srv('io.github.x/lonely', 'Lonely', 'Does a niche thing')]
        page = self.render(rows, {})['io-github-x-lonely']
        self.assertNotIn('/servers/', page.split('<footer')[0].split('</header>', 1)[1])

    def test_at_most_three_hubs(self):
        r = srv('io.github.x/multi', 'Multi', 'Playwright Puppeteer Selenium GitHub browser')
        page = self.render([r], {r['name']: [(s, s.title(), 9) for s in ('playwright', 'puppeteer', 'selenium', 'github', 'browser')]})['io-github-x-multi']
        main = page.split('<footer')[0].split('</header>', 1)[1]
        self.assertEqual(len(re.findall(r'href="/servers/[a-z-]+/"', main)), 3)


class FooterProducts(unittest.TestCase):
    def tearDown(self):
        shell.set_hubs(())

    def test_footer_links_top_demand_hubs_that_exist_as_topics(self):
        shell.set_hubs(s for s, _, _, _ in hubs.TOPICS)
        foot = shell.footer(2026)
        topic_slugs = {s for s, _, _, _ in hubs.TOPICS}
        linked = re.findall(r'href="/servers/([a-z0-9-]+)/"', foot)
        self.assertGreaterEqual(len(linked), 8)
        self.assertTrue(set(linked) <= topic_slugs, set(linked) - topic_slugs)
        for slug in ('playwright', 'github', 'slack', 'notion'):
            self.assertIn(slug, linked)
        self.assertIn('>Popular products<', foot)

    def test_footer_never_links_a_hub_the_build_does_not_write(self):
        shell.set_hubs({'playwright'})
        foot = shell.footer(2026)
        self.assertEqual(re.findall(r'href="/servers/([a-z0-9-]+)/"', foot), ['playwright'])
        shell.set_hubs(())
        self.assertNotIn('Popular products', shell.footer(2026))


if __name__ == '__main__':
    unittest.main()
