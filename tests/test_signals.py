import datetime, gzip, json, pathlib, tempfile, unittest
import signals

NOW = datetime.datetime(2026, 12, 1, 12, tzinfo=datetime.timezone.utc)


class RepoParsing(unittest.TestCase):
    def test_only_clean_github_repos(self):
        self.assertEqual(signals.github_repo('https://github.com/microsoft/playwright-mcp'), 'microsoft/playwright-mcp')
        self.assertEqual(signals.github_repo('https://github.com/Org/Repo.git'), 'org/repo')
        self.assertEqual(signals.github_repo('https://github.com/a/b/tree/main/packages/x'), 'a/b')
        for bad in [None, '', 'https://gitlab.com/a/b', 'https://github.com/a', 'https://github.com/a/b"){x}', 'http://evil.github.com.x/a/b']:
            self.assertIsNone(signals.github_repo(bad), bad)


class GitHubBatch(unittest.TestCase):
    def test_batches_of_100_with_partial_nulls(self):
        repos = [f'o/r{i}' for i in range(150)]
        sent = []
        def post(query):
            sent.append(query)
            n = query.count('repository(')
            data = {f'r{i}': {'stargazerCount': i, 'forkCount': 1, 'pushedAt': '2026-11-18T18:50:37Z', 'isArchived': i == 3,
                              'licenseInfo': {'spdxId': 'MIT'} if i % 2 else None} for i in range(n)}
            data['r1'] = None  # deleted/renamed repo
            return {'data': data, 'errors': [{'type': 'NOT_FOUND'}]}
        out = signals.fetch_github(repos, post)
        self.assertEqual(len(sent), 2)
        self.assertNotIn('o/r1', out)
        self.assertEqual(out['o/r0'], {'stars': 0, 'forks': 1, 'pushed_at': '2026-11-18', 'archived': False, 'license': None})
        self.assertTrue(out['o/r3']['archived']); self.assertEqual(out['o/r5']['license'], 'MIT')
        self.assertIn('repository(owner: "o", name: "r149")', sent[1])

    def test_failed_batch_is_skipped_not_raised(self):
        def post(query): raise OSError('boom')
        self.assertEqual(signals.fetch_github(['a/b'], post), {})


class Npm(unittest.TestCase):
    def daily(self, n, end="2026-12-01"):
        import datetime
        e = datetime.date.fromisoformat(end)
        return [{"day": (e - datetime.timedelta(days=83 - i)).isoformat(), "downloads": n} for i in range(84)]

    def test_bulk_unscoped_and_single_scoped_return_twelve_weeks(self):
        calls = []
        def get(url):
            calls.append(url)
            if '@' in url:
                return {'downloads': self.daily(10), 'package': '@playwright/mcp'}
            return {p: ({'downloads': self.daily(1), 'package': p} if p != 'gone' else None) for p in url.rsplit('/', 1)[1].split(',')}
        out = signals.fetch_npm(['a', 'b', 'gone', '@playwright/mcp', 'bad name'], get, scoped_cap=10, end="2026-12-01")
        self.assertEqual(sorted(out), ['@playwright/mcp', 'a', 'b'])
        self.assertEqual(out['a'], {'weekly': 7, 'weeks': [7] * 12, 'through': '2026-12-01'})
        self.assertEqual(out['@playwright/mcp']['weekly'], 70)
        self.assertEqual(len(calls), 2)
        self.assertIn('/downloads/range/2026-09-09:2026-12-01/', calls[0])

    def test_weeks_sum_daily_rows_and_missing_days_count_zero(self):
        rows = self.daily(1)[7:]  # first week missing (package younger than 12 weeks)
        self.assertEqual(signals.weeks_from_daily(rows, "2026-12-01"), [0] + [7] * 11)


class Refresh(unittest.TestCase):
    def test_cache_freshness_caps_and_output(self):
        rows = [{'name': 'x/one', 'repository': 'https://github.com/o/one', 'pkg_ids': {'npm': 'one'}},
                {'name': 'x/two', 'repository': 'https://github.com/o/two', 'pkg_ids': {'npm': '@s/two'}},
                {'name': 'x/three', 'repository': None, 'pkg_ids': {}}]
        cache = {'github': {'o/one': {'stars': 7, 'forks': 0, 'pushed_at': '2026-11-01', 'archived': False, 'license': None, 'fetched': '2026-11-29'}}, 'npm': {}}
        asked = []
        def post(q):
            asked.append(q); return {'data': {'r0': {'stargazerCount': 9, 'forkCount': 2, 'pushedAt': '2026-11-30T00:00:00Z', 'isArchived': False, 'licenseInfo': None}}}
        def get(url):
            day = lambda n: [{'day': '2026-11-30', 'downloads': n}]
            return {'downloads': day(3)} if '@' in url else {'one': {'downloads': day(4)}}
        new = signals.refresh(rows, cache, post, get, now=NOW, github_cap=10, scoped_cap=10)
        self.assertEqual(len(asked), 1); self.assertIn('o', asked[0]); self.assertIn('"two"', asked[0]); self.assertNotIn('"one"', asked[0])
        self.assertEqual(new['github']['o/one']['stars'], 7)  # fresh cache kept
        self.assertEqual(new['github']['o/two']['stars'], 9)
        self.assertEqual(new['npm']['@s/two']['weekly'], 3)
        per = signals.per_server(rows, new)
        self.assertEqual(per['x/two'], {'github': {'stars': 9, 'forks': 2, 'pushed_at': '2026-11-30', 'archived': False, 'license': None, 'fetched': '2026-12-01'},
                                        'npm_weekly': 3, 'npm_fetched': '2026-12-01', 'npm_weeks': [0] * 11 + [3], 'npm_through': '2026-11-30'})
        self.assertNotIn('x/three', per)

    def test_contested_package_goes_only_to_the_server_its_mcpname_names(self):
        rows = [{'name': 'io.github.e2e-inc/e2e', 'pkg_ids': {'npm': 'e2e'}},
                {'name': 'io.github.tester-army/e2e', 'pkg_ids': {'npm': 'e2e'}},
                {'name': 'io.github.a/x', 'pkg_ids': {'npm': 'shared'}},
                {'name': 'io.github.b/x', 'pkg_ids': {'npm': 'shared'}},
                {'name': 'io.github.c/solo', 'pkg_ids': {'npm': 'solo'}}]
        manifests = {'e2e': {'mcpName': 'io.github.e2e-inc/e2e'}, 'shared': {}}
        def get(url):
            if url.startswith('https://registry.npmjs.org/'):
                return manifests[url.split('/')[3]]
            return {p: {'downloads': [{'day': '2026-11-30', 'downloads': 100}]} for p in ('e2e', 'shared', 'solo')}
        cache = signals.refresh(rows, {'github': {}, 'npm': {}}, lambda q: {}, get, now=NOW)
        per = signals.per_server(rows, cache)
        self.assertEqual(per['io.github.e2e-inc/e2e']['npm_weekly'], 100)
        self.assertNotIn('io.github.tester-army/e2e', per)
        self.assertNotIn('io.github.a/x', per)  # no mcpName: nobody gets the shared count
        self.assertNotIn('io.github.b/x', per)
        self.assertEqual(per['io.github.c/solo']['npm_weekly'], 100)  # uncontested: registry already verified it
        self.assertNotIn('owner', cache['npm']['solo'])

    def test_scoped_cap_fetches_most_starred_first(self):
        rows = [{'name': f'x/{n}', 'repository': f'https://github.com/o/{n}', 'pkg_ids': {'npm': f'@{n}/mcp'}} for n in ('aaa', 'bbb', 'zzz')]
        gh = {'o/aaa': {'stars': 1, 'fetched': '2026-12-01'}, 'o/bbb': {'stars': 5, 'fetched': '2026-12-01'}, 'o/zzz': {'stars': 900, 'fetched': '2026-12-01'}}
        asked = []
        def get(url):
            asked.append(url); return {'downloads': [{'day': '2026-11-30', 'downloads': 7}]}
        new = signals.refresh(rows, {'github': gh, 'npm': {}}, lambda q: {}, get, now=NOW, scoped_cap=1)
        self.assertEqual(list(new['npm']), ['@zzz/mcp'])

    def test_main_never_raises_and_writes_valid_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = pathlib.Path(d) / 'signals.json.gz'
            code = signals.run([{'name': 'x/a', 'repository': 'https://github.com/o/a', 'pkg_ids': {}}], pathlib.Path(d) / 'missing-cache.json.gz', out,
                               post=lambda q: (_ for _ in ()).throw(OSError('down')), get=lambda u: None, now=NOW)
            self.assertEqual(code, 0)
            body = json.loads(gzip.decompress(out.read_bytes()))
            self.assertEqual(body['schema_version'], 1); self.assertEqual(body['servers'], {})


class Capture(unittest.TestCase):
    LONG = 'Query PostgreSQL databases with read-only SQL from any MCP client.'

    def rec(self, name, status, days, repo='https://github.com/o/x', packages=True, description=None, remotes=False):
        ts = (NOW - datetime.timedelta(days=days)).isoformat().replace('+00:00', 'Z')
        server = {'name': name}
        if description is not None:
            server['description'] = description
        if repo:
            server['repository'] = {'url': repo}
        if packages:
            server['packages'] = [{'registryType': 'npm', 'identifier': name.split('/')[-1]}]
        if remotes:
            server['remotes'] = [{'type': 'streamable-http', 'url': 'https://example.com/mcp'}]
        return {'server': server, '_meta': {'io.modelcontextprotocol.registry/official': {'status': status, 'updatedAt': ts}}}

    def names(self, records):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / 'records.json').write_text(json.dumps({'servers': records}))
            return signals.rows_from_capture(d, now=NOW)

    def test_rows_limited_to_active_and_indexable_window(self):
        rows = self.names([
            self.rec('a/new', 'active', 3),
            self.rec('a/mid', 'active', 100, description=self.LONG),
            self.rec('a/old', 'active', 200, description=self.LONG),
            self.rec('a/del', 'deleted', 1),
        ])
        self.assertEqual([r['name'] for r in rows], ['a/new', 'a/mid'])
        self.assertEqual(rows[0]['pkg_ids'], {'npm': 'new'})

    def test_rows_skip_tail_only_records(self):
        """Signals are fetched for Listed and Head candidates only.

        Listed: active and updated within the publication window.
        Head candidate: active, inside the indexable window, with a repository URL,
        a package or remote, and a real description. Tail-only records are skipped.
        """
        rows = self.names([
            self.rec('a/listed-thin', 'active', 3, repo=None, packages=False),
            self.rec('a/listed-edge', 'active', 30, repo=None, packages=False),
            self.rec('a/head', 'active', 100, description=self.LONG),
            self.rec('a/head-edge', 'active', 120, description=self.LONG),
            self.rec('a/head-remote', 'active', 90, packages=False, remotes=True, description=self.LONG),
            self.rec('a/tail-short', 'active', 100, description='MCP server'),
            self.rec('a/tail-norepo', 'active', 100, repo=None, description=self.LONG),
            self.rec('a/tail-noconnect', 'active', 100, packages=False, description=self.LONG),
            self.rec('a/tail-js', 'active', 100, repo='javascript:alert(1)', description=self.LONG),
            self.rec('a/old', 'active', 121, description=self.LONG),
            self.rec('a/deleted', 'deleted', 1, description=self.LONG),
        ])
        self.assertEqual(
            [r['name'] for r in rows],
            ['a/listed-thin', 'a/listed-edge', 'a/head', 'a/head-edge', 'a/head-remote'],
        )

    def test_rows_from_capture_reads_mirror_data_json(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / 'data.json').write_text(json.dumps({'servers': [self.rec('a/listed', 'active', 1)]}))
            rows = signals.rows_from_capture(d, now=NOW)
        self.assertEqual([r['name'] for r in rows], ['a/listed'])

    def test_signal_windows_match_publication_rules(self):
        import release_pipeline
        self.assertEqual(getattr(signals, 'RECENCY_DAYS', None), release_pipeline.RECENCY_DAYS)
        self.assertEqual(signals.INDEXABLE_DAYS, release_pipeline.INDEXABLE_DAYS)
        self.assertEqual(getattr(signals, 'MIN_DESCRIPTION', None), release_pipeline.MIN_DESCRIPTION)
        self.assertEqual(release_pipeline.INDEXABLE_DAYS, 120)
        self.assertEqual(release_pipeline.RECENCY_DAYS, 30)

if __name__ == '__main__':
    unittest.main()


class BuildIntegration(unittest.TestCase):
    def test_pages_show_dated_signals_and_build_without_them_is_unchanged(self):
        import contextlib, io, zlib
        import test_publication_filter as tpf
        from release_pipeline import build
        case = tpf.PublicationFilter('test_catalog_can_never_be_empty'); case.setUp()
        try:
            rec = tpf.record('org.example/star')
            rec['server']['repository'] = {'url': 'https://github.com/example/star', 'source': 'github'}
            rec['server']['packages'] = [{'registryType': 'npm', 'identifier': 'star-mcp', 'transport': {'type': 'stdio'}}]
            plain_manifest, plain = case.build([rec], {}, 'plain')
            sig = case.root / 'signals.json.gz'
            sig.write_bytes(gzip.compress(json.dumps({'schema_version': 1, 'generated_at': '2026-12-01T10:00:00+00:00', 'servers': {'org.example/star': {
                'github': {'stars': 40141, 'forks': 3497, 'pushed_at': '2026-11-18', 'archived': False, 'license': 'Apache-2.0', 'fetched': '2026-12-01'},
                'npm_weekly': 9076986, 'npm_fetched': '2026-12-01'}}}).encode()))
            capture = case.root / 'capture-sig'; out = case.root / 'sig'
            page = json.dumps({'servers': [rec], 'metadata': {'count': 1}}).encode()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                tpf.collect(capture, fetch=lambda _: page, delay=0)
                manifest = build(capture, out, case.repo, signals=sig)
            pages, body = case.pages(out)
            slug = next(k for k, v in pages.items() if v['identity'] == 'org.example/star')
            text = body(slug)
            self.assertIn('40,141', text); self.assertIn('3,497', text); self.assertIn('Apache-2.0', text); self.assertIn('9,076,986', text)
            self.assertIn('GitHub data fetched Dec 1, 2026', text)
            self.assertIn('Its GitHub repository has 40,141 stars', text)
            data = json.loads((out / '.vercel/output/static/data.json').read_text())
            self.assertEqual(data['servers'][0]['stars'], 40141)
            self.assertEqual(manifest['signals']['servers_with_github'], 1)
            self.assertEqual(len(manifest['signals']['sha256']), 64)
            pages0, body0 = case.pages(plain)
            self.assertNotIn('GitHub data fetched', body0(next(iter(pages0))))
            self.assertIsNone(plain_manifest.get('signals'))
        finally:
            case.temp.cleanup()
