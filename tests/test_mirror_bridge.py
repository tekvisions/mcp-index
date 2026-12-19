"""Mirror export acceptance, promotion shrinkage gates, and workflow YAML."""
import contextlib, datetime, io, json, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

import mirror
import registry_collect
import release_pipeline
from registry_collect import collect
from release_pipeline import ReleaseError, build

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_publication_filter import record

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT


def metrics(head, listed, repos):
    return {'head_count': head, 'listed_count': listed, 'confirmed_repositories': repos}


def snapshot(head, listed, repos, legacy=False):
    body = {'search_records': listed, 'indexable_policy': {'indexable_pages': head}}
    if not legacy:
        body['promotion_metrics'] = metrics(head, listed, repos)
    return body


class MirrorCapture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        for name in ('index.source.html', 'packed_pages.js', 'vercel.json', 'style.css', 'app.js'):
            shutil.copyfile(SOURCE / name, self.repo / name)
        (self.repo / 'route-history.json').write_text(json.dumps({'schema_version': 1, 'routes': {}}))

    def capture(self, records, name='capture'):
        dest = self.root / name
        page = json.dumps({'servers': records, 'metadata': {'count': len(records)}}).encode()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            collect(dest, fetch=lambda url: page, delay=0)
        return dest

    def export(self, records):
        captured = self.capture(records)
        db = self.root / 'mirror.sqlite'
        mirror.seed(str(db), from_capture=captured)
        exported = self.root / 'export'
        mirror.export(str(db), exported)
        return captured, exported

    def test_build_accepts_a_verified_v2_mirror_export(self):
        captured, exported = self.export([record('org.example/fresh')])
        out = self.root / 'built'
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            manifest = build(exported, out, self.repo)
        receipt = json.loads((exported / 'receipt.json').read_text())
        self.assertEqual(receipt['schema_version'], 2)
        self.assertEqual(manifest['snapshot']['search_records'], 1)
        self.assertEqual(manifest['source_records_sha256'], receipt['sha256'])
        self.assertEqual(manifest['snapshot']['records_sha256'], receipt['sha256'])
        promo = manifest['snapshot']['promotion_metrics']
        self.assertEqual(promo['listed_count'], manifest['snapshot']['search_records'])
        self.assertEqual(promo['head_count'], manifest['snapshot']['indexable_policy']['indexable_pages'])

    def test_load_capture_reads_v2_export_without_registry_verify(self):
        captured, exported = self.export([record('org.example/fresh'), record('org.example/gone', status='deleted')])
        with mock.patch('release_pipeline.registry_collect.verify', wraps=registry_collect.verify) as spy:
            receipt, servers = release_pipeline.load_capture(exported)
        spy.assert_not_called()
        self.assertEqual(servers, json.loads((captured / 'records.json').read_text())['servers'])
        self.assertEqual(receipt['schema_version'], 2)
        self.assertEqual(receipt['total_records'], 2)
        self.assertEqual(receipt['records_sha256'], json.loads((exported / 'receipt.json').read_text())['sha256'])
        self.assertTrue(receipt['finished_at'])
        self.assertEqual(receipt['pages'], [])

    def test_v2_accepts_records_json_when_the_hash_matches(self):
        _, exported = self.export([record('org.example/fresh')])
        data = exported / 'data.json'
        (exported / 'records.json').write_bytes(data.read_bytes())
        data.unlink()
        _, servers = release_pipeline.load_capture(exported)
        self.assertEqual([row['server']['name'] for row in servers], ['org.example/fresh'])

    def test_v1_capture_still_uses_registry_verify(self):
        captured = self.capture([record('org.example/fresh')])
        with mock.patch('release_pipeline.registry_collect.verify', wraps=registry_collect.verify) as spy:
            receipt, servers = release_pipeline.load_capture(captured)
        spy.assert_called_once()
        self.assertEqual(receipt['schema_version'], 1)
        self.assertEqual(servers[0]['server']['name'], 'org.example/fresh')

    def test_incomplete_v1_capture_is_still_rejected(self):
        captured = self.capture([record('org.example/fresh')])
        path = captured / 'records.json'
        path.write_text(path.read_text().replace('org.example/fresh', 'org.example/tampered'))
        with self.assertRaises(registry_collect.CollectionError):
            release_pipeline.load_capture(captured)

    def test_hash_mismatch_is_rejected(self):
        _, exported = self.export([record('org.example/fresh')])
        payload = exported / 'data.json'
        payload.write_bytes(payload.read_bytes() + b' ')
        with self.assertRaises(ReleaseError):
            release_pipeline.load_capture(exported)

    def test_incomplete_mirror_export_is_rejected(self):
        _, exported = self.export([record('org.example/fresh')])
        path = exported / 'receipt.json'
        receipt = json.loads(path.read_text())
        receipt['complete'] = False
        path.write_text(json.dumps(receipt))
        with self.assertRaises(ReleaseError):
            release_pipeline.load_capture(exported)

    def test_count_mismatch_is_rejected(self):
        _, exported = self.export([record('org.example/fresh')])
        path = exported / 'receipt.json'
        receipt = json.loads(path.read_text())
        receipt['total_count'] = receipt['total_count'] + 1
        path.write_text(json.dumps(receipt))
        with self.assertRaises(ReleaseError):
            release_pipeline.load_capture(exported)

    def test_missing_payload_is_rejected(self):
        _, exported = self.export([record('org.example/fresh')])
        (exported / 'data.json').unlink()
        with self.assertRaises(ReleaseError):
            release_pipeline.load_capture(exported)

    def test_stale_mirror_export_is_rejected(self):
        _, exported = self.export([record('org.example/fresh')])
        path = exported / 'receipt.json'
        receipt = json.loads(path.read_text())
        old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=15)).strftime('%Y-%m-%dT%H:%M:%SZ')
        receipt['last_reconcile_at'] = old
        receipt['last_incremental_at'] = old
        path.write_text(json.dumps(receipt))
        with self.assertRaises(ReleaseError):
            release_pipeline.load_capture(exported)

    def test_unknown_receipt_schema_is_rejected(self):
        _, exported = self.export([record('org.example/fresh')])
        path = exported / 'receipt.json'
        receipt = json.loads(path.read_text())
        receipt['schema_version'] = 9
        path.write_text(json.dumps(receipt))
        with self.assertRaises(ReleaseError):
            release_pipeline.load_capture(exported)


class Shrinkage(unittest.TestCase):
    def repos(self, count=20):
        return {f'org.example/s{i}': f'https://github.com/example/s{i}' for i in range(count)}

    def test_head_drop_over_10_percent_blocks_and_10_percent_passes(self):
        previous = metrics(100, 200, self.repos())
        over = metrics(89, 200, self.repos())
        exact = metrics(90, 200, self.repos())
        self.assertEqual(release_pipeline.shrinkage_blocks(over, previous), ['head'])
        self.assertEqual(release_pipeline.shrinkage_blocks(exact, previous), [])

    def test_listed_drop_over_15_percent_blocks_and_15_percent_passes(self):
        previous = metrics(100, 200, self.repos())
        over = metrics(100, 169, self.repos())
        exact = metrics(100, 170, self.repos())
        self.assertEqual(release_pipeline.shrinkage_blocks(over, previous), ['listed'])
        self.assertEqual(release_pipeline.shrinkage_blocks(exact, previous), [])

    def test_confirmed_repository_churn_over_5_percent_blocks_and_5_percent_passes(self):
        previous = metrics(100, 200, self.repos())
        changed = self.repos()
        changed['org.example/s0'] = 'https://github.com/example/changed'
        exact = metrics(100, 200, changed)
        churned = self.repos()
        churned['org.example/s0'] = 'https://github.com/example/changed'
        del churned['org.example/s1']
        over = metrics(100, 200, churned)
        grown = self.repos()
        grown['org.example/new'] = 'https://github.com/example/new'
        self.assertEqual(release_pipeline.shrinkage_blocks(exact, previous), [])
        self.assertEqual(release_pipeline.shrinkage_blocks(over, previous), ['repositories'])
        self.assertEqual(release_pipeline.shrinkage_blocks(metrics(100, 200, grown), previous), [])

    def test_all_three_gates_block_and_allow_shrinkage_clears_them(self):
        previous = metrics(100, 100, self.repos())
        churned = self.repos()
        churned['org.example/s0'] = 'https://github.com/example/changed'
        del churned['org.example/s1']
        candidate = metrics(89, 84, churned)
        self.assertEqual(release_pipeline.shrinkage_blocks(candidate, previous), ['head', 'listed', 'repositories'])
        self.assertEqual(release_pipeline.shrinkage_blocks(candidate, previous, allow_shrinkage=True), [])

    def test_legacy_snapshot_still_gates_head_and_listed(self):
        previous = release_pipeline.metrics_from_snapshot(snapshot(50, 100, None, legacy=True))
        candidate = release_pipeline.metrics_from_snapshot(snapshot(40, 100, {}))
        self.assertIsNone(previous['confirmed_repositories'])
        self.assertEqual(release_pipeline.shrinkage_blocks(candidate, previous), ['head'])

    def test_cli_refuses_shrinkage_unless_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repos = self.repos()
            (root / 'candidate.json').write_text(json.dumps(snapshot(89, 84, {})))
            (root / 'previous.json').write_text(json.dumps(snapshot(100, 100, repos)))
            cmd = [sys.executable, str(ROOT / 'release_pipeline.py'), 'gate',
                   '--snapshot', str(root / 'candidate.json'), '--previous', str(root / 'previous.json')]
            blocked = subprocess.run(cmd, capture_output=True, text=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn('head', blocked.stderr.lower())
            self.assertIn('listed', blocked.stderr.lower())
            self.assertIn('repositor', blocked.stderr.lower())
            allowed = subprocess.run(cmd + ['--allow-shrinkage'], capture_output=True, text=True)
            self.assertEqual(allowed.returncode, 0, allowed.stderr)


class WorkflowYaml(unittest.TestCase):
    def load(self, name):
        path = ROOT / '.github' / 'workflows' / name
        text = path.read_text()
        doc = workflow_yaml(text)
        try:
            import yaml
        except ImportError:
            return doc
        self.assertEqual(doc, yaml.safe_load(text), name)
        return doc

    def trigger(self, doc):
        return doc.get('on', doc.get(True))

    def test_workflows_parse(self):
        for name in ('update.yml', 'mirror-sync.yml'):
            doc = self.load(name)
            self.assertIsInstance(doc, dict, name)
            self.assertIn('jobs', doc, name)

    def test_mirror_sync_schedule_dispatch_and_release_contract(self):
        doc = self.load('mirror-sync.yml')
        self.assertEqual(doc['permissions'], {'contents': 'write'})
        self.assertEqual(doc['concurrency'], {'group': 'mirror-state', 'cancel-in-progress': False})
        trigger = self.trigger(doc)
        crons = [row['cron'] for row in trigger['schedule']]
        self.assertEqual(crons, ['17 */6 * * *', '17 3 * * 0'])
        mode = trigger['workflow_dispatch']['inputs']['mode']
        self.assertEqual(mode['options'], ['sync', 'reconcile', 'seed'])
        script = '\n'.join(step.get('run', '') for step in doc['jobs']['mirror']['steps'] if isinstance(step, dict))
        self.assertIn('set -euo pipefail', script)
        self.assertIn('python3 mirror.py seed --db mirror.sqlite', script)
        self.assertIn('python3 mirror.py "$MODE" --db mirror.sqlite', script)
        self.assertIn('mirror-prev.sqlite.gz', script)
        self.assertIn('checkpoint.json', script)
        self.assertIn('--clobber', script)
        self.assertIn('mirror-state', script)
        self.assertIn('gh release upload', script[script.index('python3 mirror.py "$MODE"'):])
        self.assertNotRegex(script, r'mirror\.py[^\n]*\|\|')
        self.assertNotIn('secrets.', script)

    def test_update_uses_the_mirror_and_shrinkage_gate(self):
        text = (ROOT / '.github' / 'workflows' / 'update.yml').read_text()
        doc = self.load('update.yml')
        self.assertNotIn('registry_collect.py', text)
        self.assertIn('python3 mirror.py sync --db .release/mirror/mirror.sqlite', text)
        self.assertIn('python3 mirror.py export --db .release/mirror/mirror.sqlite --out .release/capture', text)
        self.assertIn('signals-cache.json.gz', text)
        self.assertIn('release_pipeline.py gate', text)
        self.assertIn('--allow-shrinkage', text)
        self.assertIn('secrets.VERCEL_TOKEN', text)
        self.assertNotIn('secrets.', text.replace('secrets.VERCEL_TOKEN', ''))
        joined = '\n'.join(step.get('run', '') for step in doc['jobs']['refresh']['steps'] if isinstance(step, dict))
        self.assertLess(joined.index('mirror.py export'), joined.index('release_pipeline.py build'))
        self.assertLess(joined.index('release_pipeline.py gate'), joined.index('--promote'))

"""Stdlib YAML subset loader for GitHub workflow files. Mirrors PyYAML 1.1 safe_load."""
import re

_BOOL = {
    'true': True, 'false': False,
    'yes': True, 'no': False,
    'on': True, 'off': False,
    'y': True, 'n': False,
}
_BLOCK = re.compile(r'^([|>])([+-]?)$')


def _unescape_double(text):
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch != '\\':
            out.append(ch)
            i += 1
            continue
        i += 1
        esc = text[i]
        out.append({'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '"': '"'}.get(esc, esc))
        i += 1
    return ''.join(out)


def _split_flow(text):
    parts = []
    buf = []
    quote = None
    for ch in text:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
            buf.append(ch)
            continue
        if ch == ',':
            parts.append(''.join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = ''.join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _flow(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == '[' and text[-1] == ']':
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part) for part in _split_flow(inner)]
    if len(text) >= 2 and text[0] == '{' and text[-1] == '}':
        inner = text[1:-1].strip()
        node = {}
        if not inner:
            return node
        for part in _split_flow(inner):
            key, sep, value = part.partition(':')
            if not sep:
                raise ValueError('flow map entry: ' + part)
            node[_scalar(key.strip())] = _scalar(value.strip()) if value.strip() else None
        return node
    return None


def _scalar(text):
    text = text.strip()
    flowed = _flow(text)
    if flowed is not None:
        return flowed
    if text == '' or text in ('~', 'null', 'Null', 'NULL'):
        return None
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
        body = text[1:-1]
        return _unescape_double(body) if text[0] == '"' else body.replace("''", "'")
    if text in _BOOL:
        return _BOOL[text]
    if re.fullmatch(r'-?(0|[1-9][0-9]*)', text):
        return int(text)
    if re.fullmatch(r'-?(0|[1-9][0-9]*)\.[0-9]+', text):
        return float(text)
    return text


class _Parser:
    def __init__(self, text):
        self.lines = text.splitlines()
        self.i = 0

    def _blank_or_comment(self, line):
        stripped = line.strip()
        return stripped == '' or stripped.startswith('#')

    def _indent(self, line):
        return len(line) - len(line.lstrip(' '))

    def _strip_comment(self, line):
        out = []
        quote = None
        for ch in line:
            if quote:
                out.append(ch)
                if ch == quote:
                    quote = None
                continue
            if ch in ('"', "'"):
                quote = ch
                out.append(ch)
                continue
            if ch == '#':
                break
            out.append(ch)
        return ''.join(out).rstrip()

    def _next(self):
        while self.i < len(self.lines):
            line = self.lines[self.i]
            if self._blank_or_comment(line):
                self.i += 1
                continue
            return self._indent(line), self._strip_comment(line).strip()
        return None

    def parse(self):
        found = self._next()
        if found is None:
            return None
        indent, _ = found
        return self._node(indent)

    def _node(self, indent):
        found = self._next()
        if found is None or found[0] < indent:
            return None
        if found[1].startswith('- '):
            return self._list(found[0])
        return self._map(found[0])

    def _list(self, indent):
        items = []
        while True:
            found = self._next()
            if found is None or found[0] < indent:
                break
            ind, text = found
            if ind != indent or not text.startswith('- '):
                break
            self.i += 1
            rest = text[2:].strip()
            if rest == '':
                items.append(self._node(indent + 1))
                continue
            block = _BLOCK.fullmatch(rest)
            if block:
                items.append(self._block(indent, block.group(1), block.group(2)))
                continue
            if ':' in rest and not rest.startswith(('"', "'")):
                key, _, value = rest.partition(':')
                child = {}
                self._store(child, key.strip(), value, indent)
                self._map_into(child, indent + 2)
                items.append(child)
                continue
            items.append(_scalar(rest))
        return items

    def _map(self, indent):
        node = {}
        self._map_into(node, indent)
        return node

    def _map_into(self, node, indent):
        while True:
            found = self._next()
            if found is None or found[0] < indent:
                return
            ind, text = found
            if ind != indent or text.startswith('- '):
                return
            self.i += 1
            key, sep, value = text.partition(':')
            if not sep:
                raise ValueError('expected key: ' + text)
            self._store(node, key.strip(), value, ind)

    def _store(self, node, key, value, key_indent):
        value = value.strip()
        block = _BLOCK.fullmatch(value)
        if block:
            node[self._key(key)] = self._block(key_indent, block.group(1), block.group(2))
            return
        if value == '':
            node[self._key(key)] = self._node(key_indent + 1)
            return
        node[self._key(key)] = _scalar(value)

    def _key(self, key):
        parsed = _scalar(key)
        return parsed

    def _block(self, parent_indent, style, chomp):
        content = []
        content_indent = None
        while self.i < len(self.lines):
            line = self.lines[self.i]
            if line.strip() == '':
                content.append('')
                self.i += 1
                continue
            ind = self._indent(line)
            if ind <= parent_indent:
                break
            if content_indent is None:
                content_indent = ind
            if ind < content_indent:
                break
            content.append(line[content_indent:])
            self.i += 1
        while content and content[-1] == '':
            content.pop()
        if style == '|':
            text = '\n'.join(content)
            if chomp != '-':
                text += '\n'
            return text
        # folded: join neighboring non-empty lines with a space; blank lines break paragraphs
        parts = []
        paragraph = []
        for line in content:
            if line == '':
                if paragraph:
                    parts.append(' '.join(paragraph))
                    paragraph = []
                parts.append('')
            else:
                paragraph.append(line.strip())
        if paragraph:
            parts.append(' '.join(paragraph))
        text = '\n'.join(parts)
        if chomp == '+':
            text += '\n'
        elif chomp != '-':
            text += '\n'
        if chomp == '-':
            text = text.rstrip('\n')
        return text


def workflow_yaml(text):
    return _Parser(text).parse()
