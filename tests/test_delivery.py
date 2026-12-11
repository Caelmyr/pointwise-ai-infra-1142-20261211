"""End-to-end business delivery: plans, actual labels, pallets and merges."""
import json
import os
import subprocess
import sys
from pathlib import Path

from glyphyard.marking.slips import geometric_order, pallet
from glyphyard.specimens.casts import YardError

from support import EXAMPLES, YardCase, fixture


class TestDelivery(YardCase):
    def load(self, sample='independent'):
        super().load(sample)

    def test_default_local_plan_splits_dictionaries_on_mixed_evidence(self):
        self.load('mixed')
        plan = self.act('plan')
        self.assertEqual(plan['mode'], 'local')
        self.assertEqual(plan['route'], {'A': 'new', 'B': 'old'})
        self.act('activate', plan)
        first = self.ticket('a')
        second = self.ticket('b')
        self.assertEqual((first['edition'], first['wire']), ('new', 'N.1-TELTUO'))
        self.assertEqual((second['edition'], second['wire']), ('old', 'O.SLOT-2'))
        # The pallet entry must inspect the actual signed slips and refuse.
        with self.assertRaisesRegex(YardError, 'do not share one dictionary'):
            self.act('pallet', fixture('pallet'))
        view = self.act('positions', fixture('pallet'))
        self.assertFalse(view['dictionary_available'])
        self.assertEqual(view['blocked'], ['ap', 'bp'])

    def test_correct_plan_still_leaves_an_unsignable_mixed_pallet(self):
        # Even when the submitted plan is exactly the accepted commitment,
        # the pallet entry independently checks the labels actually signed.
        self.load('mixed')
        self.activate()
        self.ticket('a')
        self.ticket('b')
        with self.assertRaisesRegex(YardError, 'do not share one dictionary'):
            pallet(self.act('status'), ['ap', 'bp'])

    def test_fleet_mode_keeps_every_line_mutually_readable_until_all_qualify(self):
        self.load('mixed')
        plan = self.act('plan', 'fleet')
        self.assertEqual(plan['route'], {'A': 'old', 'B': 'old'})
        self.act('activate', plan)
        self.assertEqual(self.ticket('a')['wire'], 'O.OUTLET-1')
        self.assertEqual(self.ticket('b')['wire'], 'O.SLOT-2')
        doc = self.act('pallet', fixture('pallet'))
        self.assertEqual(doc['edition'], 'old')
        self.assertEqual([row['code'] for row in self.act('decode', doc)],
                         ['OUTLET-1', 'SLOT-2'])

    def test_independent_lines_still_deliver_one_dictionary_pallet(self):
        self.load('independent')
        self.activate()
        self.ticket('a')
        self.ticket('b')
        doc = self.act('pallet', fixture('pallet'))
        self.assertEqual(doc['edition'], 'new')
        self.assertEqual([row['code'] for row in self.act('decode', doc)],
                         ['OUTLET-1', 'SLOT-2'])
        self.assertTrue(geometric_order(self.act('status'), ['ap', 'bp'])['dictionary_available'])

    def test_merge_reconciles_route_without_touching_signed_labels(self):
        self.load('independent')
        self.activate()
        first = self.ticket('a')
        self.assertEqual(first['edition'], 'new')
        self.act('merge', fixture('merge-alpha'))
        # Evidence collapses from five roots to four on A: 1/16 exceeds 1/20.
        stat = {row['line']: row for row in self.act('stat')['lines']}
        self.assertEqual((stat['A']['roots'], stat['A']['tail'], stat['A']['eligible']),
                         (4, '1/16', False))
        # No manual activation: the public label entry already follows new evidence.
        route = self.act('route', 'A')
        self.assertEqual(route['edition'], 'old')
        self.assertEqual(route['activated_epoch'], 1)
        after = self.act('label', fixture('label-after'))
        self.assertEqual((after['edition'], after['wire'], after['epoch']),
                         ('old', 'O.REFIT-3', 1))
        # The historical slip is unchanged and replays under its original dictionary.
        self.assertEqual(self.act('receipt', 'ap'), first)
        self.assertEqual(self.act('read-label', 'ap')['code'], 'OUTLET-1')
        self.assertEqual(self.act('label', fixture('label-a')), first)
        # Mixed generations on one line cannot form a same-dictionary pallet.
        with self.assertRaisesRegex(YardError, 'do not share one dictionary'):
            self.act('pallet', ['ap', 'after'])
        # New legal orders keep flowing on the reconciled route.
        self.assertEqual(self.act('label', fixture('label-after')), after)

    def test_merge_without_an_active_plan_does_not_install_one(self):
        self.load('independent')
        self.act('merge', fixture('merge-alpha'))
        self.assertIsNone(self.act('installed')['mode'])
        self.assertEqual(self.act('route', 'A')['edition'], 'old')
        self.assertEqual(self.ticket('a')['edition'], 'old')

    def test_idempotent_merge_does_not_append_reconciliation_events(self):
        self.load('independent')
        self.activate()
        self.act('merge', fixture('merge-alpha'))
        events_before = self.act('journal', {'limit': 128})
        self.act('merge', fixture('merge-alpha'))
        self.assertEqual(self.act('journal', {'limit': 128}), events_before)

    def test_previous_plan_export_is_still_rejected_after_merge(self):
        self.load('independent')
        exported = self.activate()
        self.act('merge', fixture('merge-alpha'))
        with self.assertRaisesRegex(YardError, 'does not agree'):
            self.act('activate', exported)
        current = self.act('plan')
        self.assertEqual(current['epoch'], 1)
        self.assertEqual(current['route'], {'A': 'old', 'B': 'new'})


class TestDeliveryProcesses(YardCase):
    def run_cli(self, *argv):
        args = [sys.executable, '-m', 'glyphyard', '--dir', str(self.path), *argv]
        result = subprocess.run(args, text=True, capture_output=True, check=False,
                                env={**os.environ, 'PYTHONPATH': str(Path(EXAMPLES).parents[0] / 'src'),
                                     'PYTHONDONTWRITEBYTECODE': '1'})
        return result

    def test_full_boundary_replays_original_label_in_another_process(self):
        self.load('independent')
        self.activate()
        first = self.ticket('a')
        self.act('merge', fixture('merge-alpha'))
        # A separate process claims the post-merge order and reads back history.
        claim = self.run_cli('label', 'mill', str(EXAMPLES / 'label-after.json'))
        self.assertEqual(claim.returncode, 0, claim.stderr)
        self.assertEqual(json.loads(claim.stdout)['wire'], 'O.REFIT-3')
        replay = self.run_cli('read-label', 'mill', 'ap')
        self.assertEqual(replay.returncode, 0, replay.stderr)
        payload = json.loads(replay.stdout)
        self.assertEqual(payload, {'order': 'ap', 'edition': 'new',
                                   'code': 'OUTLET-1', 'issued_epoch': 0})
        # Re-sending the original order in the other process returns the old slip.
        resent = self.run_cli('label', 'mill', str(EXAMPLES / 'label-a.json'))
        self.assertEqual(json.loads(resent.stdout)['wire'], first['wire'])
        # The mixed-generation pallet is refused at the entry in that process.
        mixed = self.path / 'mixed-pallet.json'
        mixed.write_text(json.dumps(['ap', 'after']), encoding='utf-8')
        refused = self.run_cli('pallet', 'mill', str(mixed))
        self.assertEqual(refused.returncode, 2)
        self.assertIn('do not share one dictionary', refused.stderr)
