"""Latest-per-name SQLite mirror of the official MCP registry.

The mirror stores one row per server name. Seed loads a verified
registry_collect capture, or walks version=latest with deleted rows included.
Sync walks the same filters plus updated_since, overlapped by max(15 minutes,
twice the most recent walk). The checkpoint moves to the timestamp taken before
page one only after nextCursor is exhausted. Reconcile tombstones active rows
the full walk did not see, except rows whose registry updated_at is after that
timestamp, and aborts without writes when the non-deleted rows in the walk are fewer
than half the active mirror. Export writes records in registry_collect's compact records.json
shape, sorted by name, plus a v2 receipt.
"""
import argparse, datetime, hashlib, json, pathlib, sqlite3, sys, time, uuid, urllib.parse
import registry_collect

SCHEMA_VERSION = 1
ENDPOINT = registry_collect.ENDPOINT
OFFICIAL = registry_collect.OFFICIAL
FILTERS = registry_collect.FILTERS
MAX_PAGES = 5000
MAX_PAGE_BYTES = registry_collect.MAX_PAGE_BYTES
OVERLAP_FLOOR = datetime.timedelta(minutes=15)
RETENTION = datetime.timedelta(days=14)
INC_WARN = 6 * 3600
INC_FAIL = 36 * 3600
RECONCILE_WARN = 8 * 86400
RECONCILE_FAIL = 14 * 86400

class MirrorError(ValueError):
    pass

def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)

def parse_time(value):
    if not isinstance(value, str) or not value:
        raise MirrorError('Invalid timestamp')
    text = value[:-1] + '+00:00' if value.endswith('Z') else value
    try:
        parsed = datetime.datetime.fromisoformat(text)
    except ValueError as error:
        raise MirrorError('Invalid timestamp') from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.astimezone(datetime.timezone.utc)

def fmt(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=datetime.timezone.utc)
    return value.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def query_time(value):
    text = value.astimezone(datetime.timezone.utc).isoformat()
    return text[:-6] + 'Z' if text.endswith('+00:00') else text

def canonical(item):
    return json.dumps(item, ensure_ascii=False, separators=(',', ':'))

def checked(item):
    if not isinstance(item, dict):
        raise MirrorError('Invalid record')
    server = item.get('server')
    meta = item.get('_meta')
    official = meta.get(OFFICIAL) if isinstance(meta, dict) else None
    if not isinstance(server, dict) or not isinstance(official, dict):
        raise MirrorError('Missing record identity or official metadata')
    name = server.get('name')
    if not isinstance(name, str) or not 1 <= len(name) <= 255 or any(ord(ch) < 32 for ch in name):
        raise MirrorError('Invalid server identity')
    if official.get('isLatest') is not True:
        raise MirrorError('Latest filter not honored')
    status = official.get('status')
    if status not in ('active', 'deprecated', 'deleted'):
        raise MirrorError('Unknown registry status')
    updated = official.get('updatedAt') or official.get('publishedAt')
    if updated is not None and not isinstance(updated, str):
        raise MirrorError('Invalid registry timestamp')
    version = server.get('version')
    if version is not None and not isinstance(version, str):
        raise MirrorError('Invalid server version')
    return name, version, updated, 1 if status == 'deleted' else 0

def parse_page(raw):
    if isinstance(raw, str):
        raw = raw.encode()
    if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_PAGE_BYTES:
        raise MirrorError('Invalid page bytes')
    try:
        page = json.loads(raw)
    except json.JSONDecodeError as error:
        raise MirrorError('Malformed registry response') from error
    if not isinstance(page, dict) or not isinstance(page.get('servers'), list) or not isinstance(page.get('metadata'), dict):
        raise MirrorError('Malformed registry response')
    rows, meta = page['servers'], page['metadata']
    nxt = meta.get('nextCursor')
    if nxt is not None and (not isinstance(nxt, str) or len(nxt) > 4096):
        raise MirrorError('Invalid cursor')
    if 'count' in meta and (type(meta['count']) is not int or meta['count'] != len(rows)):
        raise MirrorError('Page count mismatch')
    if len(rows) > 100 or (not rows and nxt):
        raise MirrorError('Invalid page size or empty continuation')
    for item in rows:
        checked(item)
    return rows, nxt

def walk(fetch, query, progress, delay=0.25):
    """Follow nextCursor. progress records pages already accepted, including when a later fetch fails."""
    cursor, seen_cursors, items, names = None, set(), [], set()
    while True:
        params = dict(query)
        if cursor is not None:
            params['cursor'] = cursor
        raw = fetch(ENDPOINT + '?' + urllib.parse.urlencode(params))
        rows, nxt = parse_page(raw)
        for item in rows:
            name = checked(item)[0]
            if name in names:
                raise MirrorError('Repeated server identity')
            names.add(name)
            items.append(item)
        progress['pages'] = progress.get('pages', 0) + 1
        progress['records'] = len(items)
        if not nxt:
            return items
        if nxt in seen_cursors or nxt == cursor or progress['pages'] >= MAX_PAGES:
            raise MirrorError('Cursor cycle' if nxt in seen_cursors or nxt == cursor else 'Page budget exhausted with continuation')
        seen_cursors.add(nxt)
        cursor = nxt
        if delay > 0:
            time.sleep(delay)

def connect(db):
    path = pathlib.Path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.isolation_level = None
    con.row_factory = sqlite3.Row
    mode = con.execute('PRAGMA journal_mode=DELETE').fetchone()[0]
    if str(mode).lower() != 'delete':
        con.close()
        raise MirrorError('SQLite journal is not self-contained')
    con.execute('PRAGMA synchronous=FULL')
    return con

def init(con):
    con.execute('''CREATE TABLE IF NOT EXISTS servers (
        name TEXT PRIMARY KEY,
        payload TEXT NOT NULL,
        version TEXT,
        updated_at TEXT,
        deleted INTEGER NOT NULL,
        first_seen_at TEXT NOT NULL,
        last_seen_at TEXT NOT NULL,
        last_reconciled_run_id TEXT)''')
    con.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
    con.execute('''CREATE TABLE IF NOT EXISTS sync_runs (
        run_id TEXT PRIMARY KEY,
        mode TEXT NOT NULL,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        pages_fetched INTEGER NOT NULL DEFAULT 0,
        records_seen INTEGER NOT NULL DEFAULT 0,
        upserted INTEGER NOT NULL DEFAULT 0,
        tombstoned INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL,
        error TEXT)''')
    con.execute("INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
    found = con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]
    if found != str(SCHEMA_VERSION):
        raise MirrorError('Unknown mirror schema')

def meta_get(con):
    return {row['key']: row['value'] for row in con.execute('SELECT key, value FROM meta')}

def meta_set(con, key, value):
    con.execute(
        'INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
        (key, str(value)),
    )

def prune(con, now):
    con.execute('DELETE FROM sync_runs WHERE started_at < ?', (fmt(now - RETENTION),))

def begin_run(con, mode, started):
    run_id = uuid.uuid4().hex
    con.execute(
        '''INSERT INTO sync_runs(run_id, mode, started_at, finished_at, pages_fetched, records_seen, upserted, tombstoned, status, error)
           VALUES(?,?,?,NULL,0,0,0,0,'running',NULL)''',
        (run_id, mode, fmt(started)),
    )
    return run_id

def finish_ok(con, run_id, finished, pages, records, upserted, tombstoned):
    con.execute(
        '''UPDATE sync_runs SET finished_at=?, pages_fetched=?, records_seen=?, upserted=?, tombstoned=?, status='ok', error=NULL
           WHERE run_id=?''',
        (fmt(finished), pages, records, upserted, tombstoned, run_id),
    )

def record_error(con, run_id, error, pages, records, finished):
    con.execute(
        '''UPDATE sync_runs SET finished_at=?, pages_fetched=?, records_seen=?, upserted=0, tombstoned=0, status='error', error=?
           WHERE run_id=?''',
        (fmt(finished), pages, records, f'{type(error).__name__}: {error}', run_id),
    )

def last_walk_seconds(meta):
    """Duration of the newer of the last incremental sync and the last reconcile."""
    inc_at, rec_at = meta.get('last_incremental_at'), meta.get('last_reconcile_at')
    inc, rec = float(meta.get('last_incremental_duration_s') or 0), float(meta.get('last_reconcile_duration_s') or 0)
    if inc_at and rec_at:
        return inc if parse_time(inc_at) >= parse_time(rec_at) else rec
    return inc if inc_at else rec

def upsert(con, items, seen_at, run_id, reconcile):
    seen = fmt(seen_at)
    count = 0
    for item in items:
        name, version, updated, deleted = checked(item)
        payload = canonical(item)
        current = con.execute('SELECT first_seen_at FROM servers WHERE name=?', (name,)).fetchone()
        if current:
            if reconcile:
                con.execute(
                    '''UPDATE servers SET payload=?, version=?, updated_at=?, deleted=?, last_seen_at=?, last_reconciled_run_id=?
                       WHERE name=?''',
                    (payload, version, updated, deleted, seen, run_id, name),
                )
            else:
                con.execute(
                    '''UPDATE servers SET payload=?, version=?, updated_at=?, deleted=?, last_seen_at=? WHERE name=?''',
                    (payload, version, updated, deleted, seen, name),
                )
        else:
            con.execute(
                '''INSERT INTO servers(name, payload, version, updated_at, deleted, first_seen_at, last_seen_at, last_reconciled_run_id)
                   VALUES(?,?,?,?,?,?,?,?)''',
                (name, payload, version, updated, deleted, seen, seen, run_id if reconcile else None),
            )
        count += deleted
    return len(items), count

def tombstone_unseen(con, seen_names, started, run_id):
    marked = 0
    rows = con.execute('SELECT name, payload, updated_at FROM servers WHERE deleted=0').fetchall()
    for row in rows:
        if row['name'] in seen_names:
            continue
        if row['updated_at']:
            try:
                if parse_time(row['updated_at']) > started:
                    continue
            except MirrorError:
                pass
        item = json.loads(row['payload'])
        item['_meta'][OFFICIAL]['status'] = 'deleted'
        con.execute(
            'UPDATE servers SET payload=?, deleted=1, last_reconciled_run_id=? WHERE name=?',
            (canonical(item), run_id, row['name']),
        )
        marked += 1
    return marked

def commit(con, statements):
    con.execute('BEGIN IMMEDIATE')
    try:
        statements()
        con.execute('COMMIT')
    except Exception:
        con.execute('ROLLBACK')
        raise

def open_db(db):
    con = connect(db)
    try:
        init(con)
    except Exception:
        con.close()
        raise
    return con

def seed(db, *, from_capture=None, fetch=registry_collect.fetch_page, now=utcnow, delay=0.25):
    loaded = None
    if from_capture is not None:
        receipt = registry_collect.verify(from_capture)
        loaded = json.loads((pathlib.Path(from_capture) / 'records.json').read_text())['servers']
        if not loaded:
            raise MirrorError('Empty registry; needs operator review')
    con = open_db(db)
    try:
        if con.execute('SELECT COUNT(*) FROM servers').fetchone()[0]:
            raise MirrorError('Mirror already seeded')
        started = now()
        prune(con, started)
        run_id = begin_run(con, 'seed', started)
        progress = {'pages': 0, 'records': 0}
        try:
            if loaded is not None:
                items = loaded
                finished = parse_time(receipt['finished_at'])
                duration = (finished - parse_time(receipt['started_at'])).total_seconds()
                checkpoint = receipt['started_at']
                reconciled_at = receipt['finished_at']
                seen_at = finished
            else:
                items = walk(fetch, dict(FILTERS), progress, delay)
                if not items:
                    raise MirrorError('Empty registry; needs operator review')
                finished = now()
                duration = (finished - started).total_seconds()
                checkpoint, reconciled_at, seen_at = fmt(started), fmt(finished), finished
            def apply():
                upserted, tombstoned = upsert(con, items, seen_at, run_id, True)
                meta_set(con, 'checkpoint_updated_since', checkpoint)
                meta_set(con, 'last_reconcile_at', reconciled_at)
                meta_set(con, 'last_reconcile_duration_s', duration)
                meta_set(con, 'last_reconcile_count', len(items))
                finish_ok(con, run_id, finished if loaded is None else now(), 0 if loaded is not None else progress['pages'], len(items), upserted, tombstoned)
            commit(con, apply)
        except Exception as error:
            record_error(con, run_id, error, progress['pages'], progress['records'] or (len(loaded) if loaded else 0), now())
            if isinstance(error, MirrorError):
                raise
            raise MirrorError(str(error)) from error
        return {'run_id': run_id, 'mode': 'seed', 'status': 'ok', 'records_seen': len(items)}
    finally:
        con.close()

def _sync_or_reconcile(db, mode, fetch, now, delay):
    con = open_db(db)
    try:
        started = now()
        prune(con, started)
        run_id = begin_run(con, mode, started)
        progress = {'pages': 0, 'records': 0}
        try:
            saved = meta_get(con)
            if mode == 'sync':
                checkpoint = saved.get('checkpoint_updated_since')
                if not checkpoint:
                    raise MirrorError('Mirror has no checkpoint; seed first')
                overlap = max(OVERLAP_FLOOR, datetime.timedelta(seconds=2 * last_walk_seconds(saved)))
                query = dict(FILTERS)
                query['updated_since'] = query_time(parse_time(checkpoint) - overlap)
            else:
                query = dict(FILTERS)
            items = walk(fetch, query, progress, delay)
            if mode == 'reconcile':
                previous = con.execute('SELECT COUNT(*) FROM servers WHERE deleted=0').fetchone()[0]
                active_seen = sum(checked(item)[3] == 0 for item in items)
                if previous and active_seen < 0.5 * previous:
                    raise MirrorError('Reconcile aborted: active records seen are below half the active mirror')
            finished = now()
            def apply():
                upserted, feed_tombstones = upsert(con, items, finished, run_id, mode == 'reconcile')
                tombstoned = feed_tombstones
                if mode == 'reconcile':
                    tombstoned = tombstone_unseen(con, {checked(item)[0] for item in items}, started, run_id)
                    meta_set(con, 'last_reconcile_at', fmt(finished))
                    meta_set(con, 'last_reconcile_duration_s', (finished - started).total_seconds())
                    meta_set(con, 'last_reconcile_count', len(items))
                else:
                    meta_set(con, 'last_incremental_at', fmt(finished))
                    meta_set(con, 'last_incremental_duration_s', (finished - started).total_seconds())
                meta_set(con, 'checkpoint_updated_since', fmt(started))
                finish_ok(con, run_id, finished, progress['pages'], len(items), upserted, tombstoned)
            commit(con, apply)
        except Exception as error:
            record_error(con, run_id, error, progress['pages'], progress['records'], now())
            if isinstance(error, MirrorError):
                raise
            raise MirrorError(str(error)) from error
        return {'run_id': run_id, 'mode': mode, 'status': 'ok', 'records_seen': len(items)}
    finally:
        con.close()

def sync(db, *, fetch=registry_collect.fetch_page, now=utcnow, delay=0.25):
    return _sync_or_reconcile(db, 'sync', fetch, now, delay)

def reconcile(db, *, fetch=registry_collect.fetch_page, now=utcnow, delay=0.25):
    return _sync_or_reconcile(db, 'reconcile', fetch, now, delay)

def _age(value, now):
    if not value:
        return None
    return (now - parse_time(value)).total_seconds()

def export(db, out, *, now=utcnow):
    out = pathlib.Path(out)
    if out.exists() and not out.is_dir():
        raise MirrorError('Export destination must be a directory')
    con = open_db(db)
    try:
        saved = meta_get(con)
        current = now()
        fresh_stamps = [parse_time(saved[key]) for key in ('last_incremental_at', 'last_reconcile_at') if saved.get(key)]
        fresh_age = None if not fresh_stamps else (current - max(fresh_stamps)).total_seconds()
        rec_age = _age(saved.get('last_reconcile_at'), current)
        if fresh_age is None or fresh_age > INC_FAIL:
            raise MirrorError('last registry walk is missing' if fresh_age is None else 'last registry walk is older than 36h')
        if rec_age is None or rec_age > RECONCILE_FAIL:
            raise MirrorError('last reconcile is missing' if rec_age is None else 'last reconcile is older than 14d')
        if fresh_age > INC_WARN:
            print('warning: last registry walk is older than 6h', file=sys.stderr)
        if rec_age > RECONCILE_WARN:
            print('warning: last reconcile is older than 8d', file=sys.stderr)
        rows = sorted(con.execute('SELECT name, payload FROM servers'), key=lambda row: row['name'])
        active = con.execute('SELECT COUNT(*) FROM servers WHERE deleted=0').fetchone()[0]
        total = len(rows)
        raw = json.dumps({'servers': [json.loads(row['payload']) for row in rows]}, ensure_ascii=False, separators=(',', ':')).encode()
    finally:
        con.close()
    receipt = {
        'schema_version': 2,
        'complete': True,
        'mirror_schema_version': SCHEMA_VERSION,
        'last_incremental_at': saved.get('last_incremental_at'),
        'last_reconcile_at': saved.get('last_reconcile_at'),
        'active_count': active,
        'total_count': total,
        'sha256': hashlib.sha256(raw).hexdigest(),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / 'data.json').write_bytes(raw)
    (out / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2))
    return receipt

def main(argv=None, *, fetch=registry_collect.fetch_page, now=utcnow, delay=0.25):
    parser = argparse.ArgumentParser(description='SQLite mirror of the official MCP registry')
    commands = parser.add_subparsers(dest='command', required=True)
    seed_cmd = commands.add_parser('seed')
    seed_cmd.add_argument('--db', required=True)
    seed_cmd.add_argument('--from-capture')
    for name in ('sync', 'reconcile'):
        cmd = commands.add_parser(name)
        cmd.add_argument('--db', required=True)
    export_cmd = commands.add_parser('export')
    export_cmd.add_argument('--db', required=True)
    export_cmd.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'seed':
            result = seed(args.db, from_capture=args.from_capture, fetch=fetch, now=now, delay=delay)
        elif args.command == 'sync':
            result = sync(args.db, fetch=fetch, now=now, delay=delay)
        elif args.command == 'reconcile':
            result = reconcile(args.db, fetch=fetch, now=now, delay=delay)
        else:
            result = export(args.db, args.out, now=now)
    except (MirrorError, registry_collect.CollectionError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

if __name__ == '__main__':
    sys.exit(main())
