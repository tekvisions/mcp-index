"""SQLite registry mirror: seed/export parity, incremental sync, reconcile, freshness."""
import contextlib, datetime, hashlib, io, json, pathlib, sqlite3, tempfile, unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import registry_collect
from registry_collect import OFFICIAL, collect
import mirror

NOW = datetime.datetime(2026, 12, 18, 12, 0, tzinfo=datetime.timezone.utc)
HOUR = datetime.timedelta(hours=1)
DAY = datetime.timedelta(days=1)


def z(dt):
    return dt.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def parse(value):
    text = value[:-1] + '+00:00' if value.endswith('Z') else value
    parsed = datetime.datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.astimezone(datetime.timezone.utc)


def item(name, version='1.0.0', status='active', updated='2026-12-01T00:00:00Z', description=None):
    return {
        'server': {
            'name': name,
            'version': version,
            'title': name.split('/')[-1],
            'description': description if description is not None else name,
        },
        '_meta': {OFFICIAL: {
            'status': status, 'isLatest': True, 'publishedAt': updated, 'updatedAt': updated,
        }},
    }


def page(rows, cursor):
    return json.dumps({'servers': rows, 'metadata': {'count': len(rows), 'nextCursor': cursor}}).encode()


def meta_of(db):
    con = sqlite3.connect(db)
    try:
        return dict(con.execute('SELECT key, value FROM meta'))
    finally:
        con.close()


def servers_of(db):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in con.execute('SELECT * FROM servers ORDER BY name')]
    finally:
        con.close()


def runs_of(db):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in con.execute('SELECT * FROM sync_runs ORDER BY started_at, run_id')]
    finally:
        con.close()


def set_meta(db, **values):
    con = sqlite3.connect(db)
    try:
        for key, value in values.items():
            con.execute(
                'INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                (key, value),
            )
        con.commit()
    finally:
        con.close()


class MirrorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.db = str(self.root / 'mirror.sqlite')

    def capture(self, pages, name='capture'):
        dest = self.root / name
        blobs = iter(pages)
        collect(dest, fetch=lambda url: next(blobs), delay=0)
        return dest

    def seed_capture(self, rows, name='capture'):
        """One alphabetical page, the order a real latest-version walk returns."""
        ordered = sorted(rows, key=lambda row: row['server']['name'])
        return self.capture([page(ordered, None)], name)

    def urls_of(self, pages):
        urls = []
        blobs = iter(pages)

        def fetch(url):
            urls.append(url)
            return next(blobs)

        return urls, fetch

    def test_seed_export_matches_registry_collect_records(self):
        rows = [
            item('org.example/alpha', description='café catalog'),
            item('org.example/bravo', status='deleted', updated='2026-11-02T00:00:00Z'),
            item('org.example/charlie', version='2.0.0'),
        ]
        captured = self.seed_capture(rows)
        mirror.seed(self.db, from_capture=captured)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            mirror.export(self.db, self.root / 'out')
        exported = (self.root / 'out' / 'data.json').read_bytes()
        self.assertEqual(exported, (captured / 'records.json').read_bytes())
        self.assertEqual(err.getvalue(), '')
        receipt = json.loads((self.root / 'out' / 'receipt.json').read_text())
        self.assertEqual(receipt['schema_version'], 2)
        self.assertTrue(receipt['complete'])
        self.assertEqual(receipt['mirror_schema_version'], 1)
        self.assertIsNone(receipt['last_incremental_at'])
        self.assertTrue(receipt['last_reconcile_at'])
        self.assertEqual(receipt['active_count'], 2)
        self.assertEqual(receipt['total_count'], 3)
        self.assertEqual(receipt['sha256'], hashlib.sha256(exported).hexdigest())
        stored = servers_of(self.db)
        self.assertEqual([row['name'] for row in stored], [row['server']['name'] for row in sorted(rows, key=lambda r: r['server']['name'])])
        self.assertEqual([row['deleted'] for row in stored], [0, 1, 0])
        con = sqlite3.connect(self.db)
        try:
            columns = con.execute('PRAGMA table_info(servers)').fetchall()
        finally:
            con.close()
        self.assertEqual([col[1] for col in columns if col[5]], ['name'])
        self.assertFalse(pathlib.Path(self.db + '-wal').exists())
        self.assertFalse(pathlib.Path(self.db + '-shm').exists())
        saved = meta_of(self.db)
        self.assertEqual(saved['schema_version'], '1')
        self.assertEqual(saved['checkpoint_updated_since'], json.loads((captured / 'receipt.json').read_text())['started_at'])
        self.assertEqual(saved['last_reconcile_count'], '3')

    def test_live_seed_checkpoints_the_time_before_the_first_page(self):
        urls, fetch = self.urls_of([page([item('org.example/alpha'), item('org.example/bravo')], None)])
        mirror.seed(self.db, fetch=fetch, now=lambda: NOW, delay=0)
        query = parse_qs(urlsplit(urls[0]).query)
        self.assertEqual(query['limit'], ['100'])
        self.assertEqual(query['version'], ['latest'])
        self.assertEqual(query['include_deleted'], ['true'])
        self.assertNotIn('updated_since', query)
        self.assertNotIn('cursor', query)
        saved = meta_of(self.db)
        self.assertEqual(saved['checkpoint_updated_since'], z(NOW))
        self.assertEqual(saved['last_reconcile_at'], z(NOW))
        self.assertNotIn('last_incremental_at', saved)

    def test_sync_overlap_floor_is_fifteen_minutes(self):
        self.seed_capture([item('org.example/alpha')])
        mirror.seed(self.db, from_capture=self.root / 'capture')
        checkpoint = meta_of(self.db)['checkpoint_updated_since']
        urls, fetch = self.urls_of([page([], None)])
        mirror.sync(self.db, fetch=fetch, now=lambda: NOW, delay=0)
        query = parse_qs(urlsplit(urls[0]).query)
        self.assertEqual(set(query), {'limit', 'version', 'include_deleted', 'updated_since'})
        self.assertEqual(query['limit'], ['100'])
        self.assertEqual(query['version'], ['latest'])
        self.assertEqual(query['include_deleted'], ['true'])
        self.assertEqual(parse(query['updated_since'][0]), parse(checkpoint) - datetime.timedelta(minutes=15))
        self.assertEqual(meta_of(self.db)['checkpoint_updated_since'], z(NOW))

    def test_sync_overlap_is_twice_the_most_recent_walk(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        set_meta(self.db, checkpoint_updated_since=z(NOW), last_reconcile_at=z(NOW - DAY), last_reconcile_duration_s='1200')
        urls, fetch = self.urls_of([page([], None)])
        mirror.sync(self.db, fetch=fetch, now=lambda: NOW, delay=0)
        since = parse_qs(urlsplit(urls[0]).query)['updated_since'][0]
        self.assertEqual(parse(since), NOW - datetime.timedelta(minutes=40))

        set_meta(self.db,
                 checkpoint_updated_since=z(NOW),
                 last_incremental_at=z(NOW),
                 last_incremental_duration_s='300',
                 last_reconcile_at=z(NOW - HOUR),
                 last_reconcile_duration_s='1200')
        urls, fetch = self.urls_of([page([], None)])
        mirror.sync(self.db, fetch=fetch, now=lambda: NOW + HOUR, delay=0)
        since = parse_qs(urlsplit(urls[0]).query)['updated_since'][0]
        self.assertEqual(parse(since), NOW - datetime.timedelta(minutes=15))

        set_meta(self.db, checkpoint_updated_since=z(NOW), last_incremental_at=z(NOW), last_incremental_duration_s='1800')
        urls, fetch = self.urls_of([page([], None)])
        mirror.sync(self.db, fetch=fetch, now=lambda: NOW + 2 * HOUR, delay=0)
        since = parse_qs(urlsplit(urls[0]).query)['updated_since'][0]
        self.assertEqual(parse(since), NOW - datetime.timedelta(minutes=60))

    def test_sync_upserts_one_row_per_name_and_applies_tombstones(self):
        mirror.seed(self.db, from_capture=self.seed_capture([
            item('org.example/alpha', version='1.0.0'),
            item('org.example/bravo', version='1.0.0'),
        ]))
        first_seen = {row['name']: row['first_seen_at'] for row in servers_of(self.db)}
        pages = [
            page([item('org.example/alpha', version='1.1.0', updated='2026-12-18T01:00:00Z')], 'org.example/alpha:1.1.0'),
            page([item('org.example/bravo', status='deleted', version='1.0.1', updated='2026-12-18T02:00:00Z')], None),
        ]
        urls, fetch = self.urls_of(pages)
        mirror.sync(self.db, fetch=fetch, now=lambda: NOW, delay=0)
        self.assertEqual(parse_qs(urlsplit(urls[1]).query)['cursor'], ['org.example/alpha:1.1.0'])
        stored = {row['name']: row for row in servers_of(self.db)}
        self.assertEqual(set(stored), {'org.example/alpha', 'org.example/bravo'})
        self.assertEqual(stored['org.example/alpha']['version'], '1.1.0')
        self.assertEqual(stored['org.example/alpha']['deleted'], 0)
        self.assertEqual(stored['org.example/alpha']['first_seen_at'], first_seen['org.example/alpha'])
        self.assertEqual(stored['org.example/bravo']['deleted'], 1)
        self.assertEqual(json.loads(stored['org.example/bravo']['payload'])['_meta'][OFFICIAL]['status'], 'deleted')
        self.assertEqual(meta_of(self.db)['checkpoint_updated_since'], z(NOW))
        self.assertEqual(meta_of(self.db)['last_incremental_at'], z(NOW))
        done = [row for row in runs_of(self.db) if row['mode'] == 'sync' and row['status'] == 'ok']
        self.assertEqual(done[-1]['pages_fetched'], 2)
        self.assertEqual(done[-1]['records_seen'], 2)
        self.assertEqual(done[-1]['upserted'], 2)
        self.assertEqual(done[-1]['tombstoned'], 1)

    def test_failed_sync_leaves_the_checkpoint_and_rows_unchanged(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        before = meta_of(self.db)['checkpoint_updated_since']
        before_rows = servers_of(self.db)

        def fetch(url):
            if 'cursor' in parse_qs(urlsplit(url).query):
                raise ConnectionError('registry dropped')
            return page([item('org.example/newcomer')], 'org.example/newcomer:1.0.0')

        with self.assertRaises(mirror.MirrorError):
            mirror.sync(self.db, fetch=fetch, now=lambda: NOW, delay=0)
        self.assertEqual(meta_of(self.db)['checkpoint_updated_since'], before)
        self.assertNotIn('last_incremental_at', meta_of(self.db))
        self.assertEqual(servers_of(self.db), before_rows)
        failed = [row for row in runs_of(self.db) if row['mode'] == 'sync']
        self.assertEqual(failed[-1]['status'], 'error')
        self.assertEqual(failed[-1]['pages_fetched'], 1)
        self.assertTrue(failed[-1]['error'])

    def test_reconcile_tombstones_unseen_rows_except_those_updated_after_the_walk_starts(self):
        rows = [
            item('org.example/alpha'),
            item('org.example/bravo'),
            item('org.example/charlie'),
            item('org.example/delta'),
            item('org.example/echo', updated='2026-12-18T13:00:00Z'),
        ]
        mirror.seed(self.db, from_capture=self.seed_capture(rows))
        set_meta(self.db, checkpoint_updated_since='2026-12-01T00:00:00Z', last_reconcile_at='2026-12-01T00:00:00Z')
        seen = [item('org.example/alpha'), item('org.example/bravo'), item('org.example/charlie')]
        urls, fetch = self.urls_of([page(seen, None)])
        mirror.reconcile(self.db, fetch=fetch, now=lambda: NOW, delay=0)
        query = parse_qs(urlsplit(urls[0]).query)
        self.assertEqual(query['version'], ['latest'])
        self.assertEqual(query['include_deleted'], ['true'])
        self.assertNotIn('updated_since', query)
        stored = {row['name']: row for row in servers_of(self.db)}
        self.assertEqual(stored['org.example/delta']['deleted'], 1)
        self.assertEqual(json.loads(stored['org.example/delta']['payload'])['_meta'][OFFICIAL]['status'], 'deleted')
        self.assertEqual(stored['org.example/echo']['deleted'], 0)
        self.assertEqual(json.loads(stored['org.example/echo']['payload'])['_meta'][OFFICIAL]['status'], 'active')
        for name in ('org.example/alpha', 'org.example/bravo', 'org.example/charlie'):
            self.assertEqual(stored[name]['deleted'], 0)
        saved = meta_of(self.db)
        self.assertEqual(saved['checkpoint_updated_since'], z(NOW))
        self.assertEqual(saved['last_reconcile_at'], z(NOW))
        self.assertEqual(saved['last_reconcile_count'], '3')
        done = [row for row in runs_of(self.db) if row['mode'] == 'reconcile'][-1]
        self.assertEqual(done['status'], 'ok')
        self.assertEqual(done['tombstoned'], 1)
        self.assertEqual(done['records_seen'], 3)

    def test_reconcile_outage_guard_aborts_without_changing_rows_or_checkpoint(self):
        mirror.seed(self.db, from_capture=self.seed_capture([
            item('org.example/alpha', version='1.0.0'),
            item('org.example/bravo'),
            item('org.example/charlie'),
            item('org.example/delta'),
        ]))
        before_meta = meta_of(self.db)
        before_rows = servers_of(self.db)
        old = z(NOW - datetime.timedelta(days=15))
        con = sqlite3.connect(self.db)
        try:
            con.execute(
                'INSERT INTO sync_runs(run_id, mode, started_at, finished_at, pages_fetched, records_seen, upserted, tombstoned, status, error) VALUES(?,?,?,?,?,?,?,?,?,?)',
                ('old-run', 'sync', old, old, 1, 1, 1, 0, 'ok', None),
            )
            con.commit()
        finally:
            con.close()
        changed = page([item('org.example/alpha', version='9.9.9')], None)
        urls, fetch = self.urls_of([changed])
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = mirror.main(['reconcile', '--db', self.db], fetch=fetch, now=lambda: NOW, delay=0)
        self.assertEqual(code, 1)
        self.assertEqual(meta_of(self.db)['checkpoint_updated_since'], before_meta['checkpoint_updated_since'])
        self.assertEqual(meta_of(self.db)['last_reconcile_at'], before_meta['last_reconcile_at'])
        self.assertEqual(servers_of(self.db), before_rows)
        self.assertEqual(servers_of(self.db)[0]['version'], '1.0.0')
        failed = [row for row in runs_of(self.db) if row['mode'] == 'reconcile'][-1]
        self.assertEqual(failed['status'], 'error')
        self.assertEqual(failed['records_seen'], 1)
        self.assertEqual(failed['upserted'], 0)
        self.assertEqual(failed['tombstoned'], 0)
        self.assertNotIn('old-run', {row['run_id'] for row in runs_of(self.db)})
        self.assertTrue(urls)

    def test_reconcile_at_exactly_half_the_active_rows_still_tombstones(self):
        mirror.seed(self.db, from_capture=self.seed_capture([
            item('org.example/alpha'),
            item('org.example/bravo'),
        ]))
        mirror.reconcile(self.db, fetch=lambda url: page([item('org.example/alpha')], None), now=lambda: NOW, delay=0)
        stored = {row['name']: row['deleted'] for row in servers_of(self.db)}
        self.assertEqual(stored, {'org.example/alpha': 0, 'org.example/bravo': 1})
        self.assertEqual(meta_of(self.db)['last_reconcile_at'], z(NOW))

    def test_default_walk_sleeps_a_quarter_second_between_pages(self):
        mirror.seed(self.db, from_capture=self.seed_capture([
            item('org.example/alpha'), item('org.example/bravo'),
        ]))
        pages = [
            page([item('org.example/alpha', version='1.1.0')], 'org.example/alpha:1.1.0'),
            page([item('org.example/bravo')], None),
        ]
        urls, fetch = self.urls_of(pages)
        with patch('mirror.time.sleep') as slept:
            mirror.sync(self.db, fetch=fetch, now=lambda: NOW)
        slept.assert_called_once_with(0.25)
        self.assertEqual(len(urls), 2)

    def test_reconcile_outage_guard_counts_only_non_deleted_records(self):
        mirror.seed(self.db, from_capture=self.seed_capture([
            item('org.example/alpha', version='1.0.0'),
            item('org.example/bravo'),
            item('org.example/charlie'),
            item('org.example/delta'),
        ]))
        before_meta = meta_of(self.db)
        before_rows = servers_of(self.db)
        returned = [
            item('org.example/alpha', version='9.9.9'),
            item('org.example/tomb-a', status='deleted'),
            item('org.example/tomb-b', status='deleted'),
            item('org.example/tomb-c', status='deleted'),
        ]
        with self.assertRaises(mirror.MirrorError):
            mirror.reconcile(self.db, fetch=lambda url: page(returned, None), now=lambda: NOW, delay=0)
        self.assertEqual(meta_of(self.db)['checkpoint_updated_since'], before_meta['checkpoint_updated_since'])
        self.assertEqual(meta_of(self.db)['last_reconcile_at'], before_meta['last_reconcile_at'])
        self.assertEqual(servers_of(self.db), before_rows)
        failed = [row for row in runs_of(self.db) if row['mode'] == 'reconcile'][-1]
        self.assertEqual(failed['status'], 'error')
        self.assertEqual(failed['records_seen'], 4)
        self.assertEqual(failed['upserted'], 0)
        self.assertEqual(failed['tombstoned'], 0)

    def test_export_warns_when_incremental_is_older_than_six_hours_or_reconcile_older_than_eight_days(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        fresh = datetime.datetime.now(datetime.timezone.utc)
        set_meta(self.db, last_incremental_at=z(fresh - datetime.timedelta(hours=7)), last_reconcile_at=z(fresh - DAY))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = mirror.main(['export', '--db', self.db, '--out', str(self.root / 'warn-inc')])
        self.assertEqual(code, 0)
        self.assertIn('6h', err.getvalue())
        self.assertTrue((self.root / 'warn-inc' / 'data.json').is_file())
        self.assertTrue((self.root / 'warn-inc' / 'receipt.json').is_file())

        set_meta(self.db, last_incremental_at=z(fresh - HOUR), last_reconcile_at=z(fresh - datetime.timedelta(days=9)))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = mirror.main(['export', '--db', self.db, '--out', str(self.root / 'warn-rec')])
        self.assertEqual(code, 0)
        self.assertIn('8d', err.getvalue())
        self.assertNotIn('6h', err.getvalue())
        self.assertTrue((self.root / 'warn-rec' / 'data.json').is_file())

    def test_export_hard_fails_when_incremental_is_older_than_thirty_six_hours(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        fresh = datetime.datetime.now(datetime.timezone.utc)
        set_meta(self.db, last_incremental_at=z(fresh - datetime.timedelta(hours=37)), last_reconcile_at=z(fresh - datetime.timedelta(hours=40)))
        out = self.root / 'stale-inc'
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = mirror.main(['export', '--db', self.db, '--out', str(out)])
        self.assertEqual(code, 1)
        self.assertIn('36h', err.getvalue())
        self.assertFalse(out.exists())

    def test_export_hard_fails_when_a_seed_has_no_incremental_and_is_older_than_thirty_six_hours(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        fresh = datetime.datetime.now(datetime.timezone.utc)
        set_meta(self.db, last_reconcile_at=z(fresh - datetime.timedelta(hours=40)))
        out = self.root / 'stale-seed'
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = mirror.main(['export', '--db', self.db, '--out', str(out)])
        self.assertEqual(code, 1)
        self.assertIn('36h', err.getvalue())
        self.assertNotIn('last_incremental_at', meta_of(self.db))
        self.assertFalse(out.exists())

    def test_export_accepts_a_recent_reconcile_after_an_old_incremental(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        fresh = datetime.datetime.now(datetime.timezone.utc)
        set_meta(self.db, last_incremental_at=z(fresh - datetime.timedelta(hours=40)), last_reconcile_at=z(fresh - HOUR))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = mirror.main(['export', '--db', self.db, '--out', str(self.root / 'fresh-reconcile')])
        self.assertEqual(code, 0)
        self.assertNotIn('36h', err.getvalue())
        self.assertNotIn('6h', err.getvalue())
        self.assertTrue((self.root / 'fresh-reconcile' / 'data.json').is_file())

    def test_export_hard_fails_when_reconcile_is_older_than_fourteen_days(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        fresh = datetime.datetime.now(datetime.timezone.utc)
        set_meta(self.db, last_incremental_at=z(fresh - HOUR), last_reconcile_at=z(fresh - datetime.timedelta(days=15)))
        out = self.root / 'stale-rec'
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = mirror.main(['export', '--db', self.db, '--out', str(out)])
        self.assertEqual(code, 1)
        self.assertIn('14d', err.getvalue())
        self.assertFalse((out / 'data.json').exists())
        self.assertFalse((out / 'receipt.json').exists())

    def test_sync_prunes_runs_older_than_fourteen_days_and_keeps_the_boundary(self):
        mirror.seed(self.db, from_capture=self.seed_capture([item('org.example/alpha')]))
        boundary = z(NOW - datetime.timedelta(days=14))
        older = z(NOW - datetime.timedelta(days=14, seconds=1))
        recent = z(NOW - DAY)
        con = sqlite3.connect(self.db)
        try:
            con.executemany(
                'INSERT INTO sync_runs(run_id, mode, started_at, finished_at, pages_fetched, records_seen, upserted, tombstoned, status, error) VALUES(?,?,?,?,?,?,?,?,?,?)',
                [
                    ('boundary', 'sync', boundary, boundary, 1, 1, 1, 0, 'ok', None),
                    ('older', 'sync', older, older, 1, 1, 1, 0, 'ok', None),
                    ('recent', 'reconcile', recent, recent, 1, 1, 1, 0, 'ok', None),
                ],
            )
            con.commit()
        finally:
            con.close()
        mirror.sync(self.db, fetch=lambda url: page([], None), now=lambda: NOW, delay=0)
        kept = {row['run_id'] for row in runs_of(self.db)}
        self.assertIn('boundary', kept)
        self.assertIn('recent', kept)
        self.assertNotIn('older', kept)
