import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from threading import Thread

from glyphyard.counter.cli import main
from glyphyard.counter.routes import RouteError, options, route
from glyphyard.counter.web import server_for
from glyphyard.specimens.casts import YardError

from support import EXAMPLES, YardCase, fixture


class TestCounter(YardCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main(['--dir', str(self.path), *argv])
        payload = json.loads(out.getvalue()) if out.getvalue() else None
        return status, payload, err.getvalue()

    def test_cli_demo_delivers_two_actual_readable_labels_and_reopens(self):
        status, report, err = self.run_cli('demo', 'mill', '--examples', str(EXAMPLES))
        self.assertEqual((status, err), (0, ''))
        self.assertEqual([x['code'] for x in report['decoded']], ['OUTLET-1', 'SLOT-2'])
        args = [sys.executable, '-m', 'glyphyard', '--dir', str(self.path), 'read-label', 'mill', 'bp']
        result = subprocess.run(args, check=True, text=True, capture_output=True,
                                env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        self.assertEqual(json.loads(result.stdout)['code'], 'SLOT-2')
        self.assertEqual(report['snapshot']['label_counts']['B']['new'], 1)

    def test_cli_invalid_documents_and_route_defaults(self):
        bad = self.path / 'bad.json'
        bad.write_text('{"casts":0,"casts":1}')
        self.assertEqual(self.run_cli('open', 'mill', str(EXAMPLES / 'lines.json'))[0], 0)
        self.assertIn('duplicate input', self.run_cli('feed', 'mill', str(bad))[2])
        self.assertIn('at least one observed', self.run_cli('freeze', 'mill')[2])
        self.assertEqual(route('GET', '/yards/mill/plan'), ('mill', 'plan', {}))
        self.assertIsNone(options('plan', {}))

    def connection(self):
        http = server_for(self.yard, '127.0.0.1', 0)
        worker = Thread(target=http.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
        worker.start()
        self.addCleanup(http.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(http.shutdown)
        con = HTTPConnection('127.0.0.1', http.server_port, timeout=3)
        self.addCleanup(con.close)
        return con

    @staticmethod
    def ask(con, method, path, data=None):
        body = json.dumps(data) if data is not None else None
        headers = {'Content-Type': 'application/json'} if body else {}
        con.request(method, path, body=body, headers=headers)
        response = con.getresponse()
        return response.status, json.loads(response.read())

    def test_http_shared_state_handles_issuance_and_readback(self):
        self.load('independent')
        http = self.connection()
        path = '/yards/mill/'
        self.assertEqual(self.ask(http, 'GET', '/healthz')[1]['service'], 'glyphyard')
        code, artifact = self.ask(http, 'GET', path + 'plan?mode=fleet')
        self.assertEqual(code, 200)
        self.assertEqual(self.ask(http, 'POST', path + 'activate', artifact)[0], 200)
        self.ticket('a')
        code, row = self.ask(http, 'POST', path + 'label', fixture('label-b'))
        self.assertEqual((code, row['wire']), (200, 'N.2-TOLS'))
        code, doc = self.ask(http, 'POST', path + 'pallet', fixture('pallet'))
        self.assertEqual(code, 200)
        self.assertEqual(self.ask(http, 'POST', path + 'decode', doc)[1][0]['code'], 'OUTLET-1')

    def test_http_bad_query_and_unsupported_request_type(self):
        http = self.connection()
        base = '/yards/mill/'
        self.assertEqual(self.ask(http, 'GET', '/missing')[0], 404)
        self.assertEqual(self.ask(http, 'GET', base + 'open')[0], 405)
        self.assertEqual(self.ask(http, 'GET', base + 'plan?mode=local&mode=fleet')[0], 400)
        http.request('POST', base + 'open', '["A"]', {'Content-Type': 'text/plain'})
        answer = http.getresponse()
        self.assertEqual(answer.status, 415)
        self.assertIn('application/json', json.loads(answer.read())['error'])
        self.assertEqual(self.ask(http, 'GET', base + 'status')[0], 400)
        with self.assertRaisesRegex(RouteError, 'unknown action'):
            route('GET', base + 'missing')

    def test_merge_keeps_capture_and_printed_label_separate(self):
        self.load('independent')
        installed = self.activate()
        label = self.ticket('a')
        merge1 = self.act('merge', fixture('merge-alpha'))
        merge2 = self.act('merge', fixture('merge-alpha'))
        self.assertEqual(merge1, merge2)
        self.assertEqual(self.act('snapshot')['mould_epoch'], 1)
        self.assertEqual(self.act('receipt', 'ap'), label)
        self.assertEqual(self.act('read-label', 'ap')['issued_epoch'], 0)
        with self.assertRaisesRegex(YardError, 'does not agree'):
            self.act('activate', installed)

    def test_reissuing_with_altered_code_refuses_without_additional_print(self):
        self.load()
        old = self.ticket('b')
        alter = {**fixture('label-b'), 'code': 'bad'}
        with self.assertRaisesRegex(YardError, 'conflicts with signed order'):
            self.act('label', alter)
        self.assertEqual(self.act('receipt', 'bp'), old)
        self.assertEqual(self.act('audit')['actions']['label'], 1)

    def test_stats_and_dispatch_lookups_share_frozen_identity(self):
        self.load()
        snapshot = self.act('snapshot')
        self.assertTrue(snapshot['frozen'])
        self.assertEqual(self.act('observe')['fingerprint'], self.act('freeze-check')['registered'])
        with self.assertRaisesRegex(YardError, 'frozen'):
            self.act('feed', fixture('independent-casts'))
        self.assertEqual(self.act('route', 'A')['edition'], 'old')

    def test_http_conflicting_merged_mould_does_not_change_existing_history(self):
        self.load()
        http = self.connection()
        base = '/yards/mill/'
        status, candidate = self.ask(http, 'POST', base + 'merge-preview', fixture('merge-alpha'))
        self.assertEqual(status, 200)
        self.assertEqual(candidate['affected_lines'], ['A'])
        self.assertEqual(self.ask(http, 'GET', base + 'snapshot')[1]['mould_epoch'], 0)
        self.assertEqual(self.ask(http, 'POST', base + 'merge', fixture('merge-alpha'))[0], 200)
        changed = {**fixture('merge-alpha'), 'right': 'a3'}
        self.assertEqual(self.ask(http, 'POST', base + 'merge', changed)[0], 400)
        self.assertEqual(self.ask(http, 'GET', base + 'snapshot')[1]['mould_epoch'], 1)
        status, history = self.ask(http, 'GET', base + 'journal?action=merge&limit=1')
        self.assertEqual(status, 200)
        self.assertEqual(history['items'][0]['subject'], 'shop-mould-check')
        self.assertEqual(len(history['items']), 1)

    def test_cli_direct_label_decode_from_a_separate_directory(self):
        self.load('independent')
        self.activate()
        self.ticket('a')
        self.ticket('b')
        status, pallet, _ = self.run_cli('pallet', 'mill', str(EXAMPLES / 'pallet.json'))
        self.assertEqual(status, 0)
        foreign = self.path / 'reader'
        foreign.mkdir()
        file = foreign / 'actual.json'
        file.write_text(json.dumps(pallet))
        command = [sys.executable, '-m', 'glyphyard', '--dir', str(foreign), 'decode', 'offline', str(file)]
        result = subprocess.run(command, text=True, capture_output=True, check=True)
        self.assertEqual([x['code'] for x in json.loads(result.stdout)], ['OUTLET-1', 'SLOT-2'])
        self.assertFalse((foreign / 'offline.json').exists())

    def test_unchanged_single_line_labels_remain_readable_without_active_plan(self):
        self.load()
        fallback = self.ticket('b')
        read = self.act('read-label', 'bp')
        self.assertEqual(fallback['wire'], 'O.SLOT-2')
        self.assertEqual(read, {'order': 'bp', 'edition': 'old', 'code': 'SLOT-2', 'issued_epoch': 0})
        self.assertEqual(self.act('issued')['aggregate'], {'old': 1, 'new': 0})
        self.assertIsNone(self.act('installed')['mode'])
        self.assertEqual(self.act('order-counts')[0], {'line': 'B', 'old': 1, 'new': 0, 'total': 1})
