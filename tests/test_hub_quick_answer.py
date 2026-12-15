"""GMI-4 (loop, Dec 14, 2026): the product hub "Quick answer" must only say what the data shows.

Live on Dec 14, 125 of 126 /servers/<topic>/ hubs said "For a plain <X> connection, <server> leads"
for whichever local server came second by npm installs, e.g. /servers/playwright/ named an
accessibility scanner, /servers/docker/ named a PostgreSQL server, and 30 hubs said a server with
0/wk "leads". 12 hubs called a server with 0 npm installs "the most-used".
"""
import re, unittest
import hubs


def srv(name, transport, weekly, updated='2026-12-01T00:00:00Z', desc='A server.'):
    return {'name': name, 'title': name.split('/')[-1].title(), 'description': desc, 'transport': transport,
            'npm_weekly': weekly, 'updated_at': updated, 'slug': re.sub('[^a-z0-9]+', '-', name.lower()).strip('-'),
            'category': 'Other'}


def answer(rows, label='Playwright'):
    body = hubs._topic_body(label, rows, '')
    return re.sub(r'<[^>]+>', '', re.search(r'Quick answer</div><p>(.*?)</p>', body, re.S).group(1))


class QuickAnswer(unittest.TestCase):
    def test_local_top_names_no_second_local_as_the_plain_pick(self):
        a = answer([srv('io.github.microsoft/playwright-mcp', 'Local', 9000),
                    srv('dev.endform/mcp', 'Remote', 80),
                    srv('io.github.someone/a11y-scanner', 'Local', 60)])
        self.assertIn('The most-used Playwright-capable MCP server this week is Playwright-Mcp', a)
        self.assertNotIn('plain', a)
        self.assertNotIn('A11Y-Scanner', a)

    def test_remote_top_names_the_most_used_local_option(self):
        a = answer([srv('com.vendor/hosted', 'Remote', 500), srv('io.github.dev/local-pg', 'Local', 40)], 'PostgreSQL')
        self.assertNotIn('plain', a)
        self.assertIn('The most-used local (stdio) option is Local-Pg (dev, 40/wk).', a)

    def test_a_local_option_with_no_installs_is_not_said_to_lead(self):
        a = answer([srv('com.vendor/hosted', 'Remote', 500), srv('io.github.dev/local-x', 'Local', 0)])
        self.assertNotIn('Local-X', a)

    def test_no_installs_is_not_called_most_used(self):
        a = answer([srv('org.a/one', 'Remote', 0, '2026-12-02T00:00:00Z'), srv('org.b/two', 'Local', 0, '2026-12-05T00:00:00Z')])
        self.assertNotIn('most-used', a)
        self.assertIn('None of the 2 servers recorded npm installs this week; the newest is Two (org.b/two).', a)


if __name__ == '__main__':
    unittest.main()
