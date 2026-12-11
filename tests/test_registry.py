from concurrent.futures import ThreadPoolExecutor
import json

from glyphyard.counter.service import Yard
from glyphyard.registry.book import Book
from glyphyard.registry.journal import activity_since, audit, event, first_issue, history
from glyphyard.registry.snapshot import check_yard, freeze_check, running_issuance
from glyphyard.specimens.casts import YardError

from support import YardCase, fixture


class TestRegistry(YardCase):
    def test_failed_transaction_leaves_snapshot_and_events_intact(self):
        self.load()
        ledger = Book(self.path)
        before = self.act('status')
        with self.assertRaisesRegex(RuntimeError, 'abort'):
            with ledger.open('mill', write=True) as state:
                event(state, 'merge', 'ghost')
                state['links'].append(fixture('merge-alpha'))
                raise RuntimeError('abort')
        self.assertEqual(self.act('status'), before)
        self.assertEqual(len(list(self.path.iterdir())), 2)

    def test_changing_yard_snapshot_file_identity_refused(self):
        self.load()
        (self.path / 'other.json').write_text((self.path / 'mill.json').read_text(), encoding='utf-8')
        with self.assertRaisesRegex(YardError, 'identity mismatch'):
            self.act('status', yard='other')
        with self.assertRaisesRegex(YardError, 'structure'):
            check_yard('mill', {'yard': 'mill'})

    def test_freeze_identifies_unmodified_frozen_input_after_merge(self):
        self.load()
        first = freeze_check(self.act('status'))
        self.assertTrue(first['matches'])
        self.act('merge', fixture('merge-alpha'))
        self.assertEqual(freeze_check(self.act('status')), first)
        written = json.loads((self.path / 'mill.json').read_text())
        self.assertEqual(written['links'][0]['record'], 'shop-mould-check')

    def test_journal_has_stable_pagination_and_issue_cursor(self):
        self.load()
        self.ticket('a')
        self.act('merge', fixture('merge-alpha'))
        self.ticket('after')
        state = self.act('status')
        start = history(state, {'limit': 2, 'action': 'label'})
        self.assertIsNone(start['next_after'])
        self.assertEqual(first_issue(state, 'ap')['number'], 4)
        self.assertEqual(activity_since(state, 1)['items'][0]['subject'], 'after')
        self.assertEqual(running_issuance(state)['aggregate'], {'old': 2, 'new': 0})
        self.assertTrue(audit(state)['counts_align'])

    def test_threaded_order_replay_is_single_actual_issuance(self):
        self.load()
        self.activate()
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(lambda _: self.ticket('a'), [0, 1]))
        self.assertEqual(result[0], result[1])
        reopened = Yard(Book(self.path))
        self.assertEqual(reopened.act('mill', 'receipt', 'ap'), result[0])
        self.assertEqual(reopened.act('mill', 'audit')['actions']['label'], 1)

    def test_history_rejects_non_integer_cursor_and_unknown_kind(self):
        self.load()
        for options in ({'after': True}, {'limit': 0}, {'action': 'other'}):
            with self.subTest(options=options), self.assertRaises(YardError):
                self.act('journal', options)
        result = self.act('journal', {'limit': 1})
        self.assertEqual(result['next_after'], 1)
        self.assertEqual(self.act('journal', {'after': 1})['items'][0]['number'], 2)
