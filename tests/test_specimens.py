from fractions import Fraction
from unittest import TestCase

from glyphyard.specimens.casts import YardError, batch, cast_rows, ident, immutable_page, limits, loss, split_record
from glyphyard.specimens.pages import line_inventory, observe, page_manifest, parse

from support import cast, fixture, ready, set_casts


class TestSpecimens(TestCase):
    def test_explicit_rational_and_invalid_value(self):
        self.assertEqual(loss('2/4'), Fraction(1, 2))
        self.assertEqual(loss('0.25'), Fraction(1, 4))
        for value in (-1, '3/0', True, 0.25):
            with self.subTest(value=value), self.assertRaises(YardError):
                loss(value)

    def test_page_orders_and_collapses_identical_replay(self):
        doc = {'page': 'p', 'casts': [cast('g'), cast('a', old='0.5'), cast('a', old='1/2')]}
        result = batch(doc, ['A'])
        self.assertEqual([row['cast'] for row in result['casts']], ['a', 'g'])
        self.assertEqual(result['casts'][0]['old'], '1/2')
        doc['casts'][2]['old'] = '3/4'
        with self.assertRaisesRegex(YardError, 'conflicting cast'):
            batch(doc, ['A'])

    def test_raw_payload_rejects_duplicate_and_invalid_encoding(self):
        with self.assertRaisesRegex(YardError, 'duplicate'):
            parse(b'{"page":"one","page":"two"}')
        with self.assertRaisesRegex(YardError, 'UTF-8'):
            parse(b'"\xff"')
        with self.assertRaisesRegex(YardError, 'too large'):
            parse(b' ' * 524289)

    def test_label_and_line_id_exclude_unsafe_paths(self):
        self.assertEqual(ident('line-1.e'), 'line-1.e')
        self.assertEqual(limits(['B', 'A']), ['A', 'B'])
        for bad in ('x/y', '../x', 'A B', '源'):
            with self.subTest(bad=bad), self.assertRaises(YardError):
                ident(bad)
        with self.assertRaisesRegex(YardError, 'different'):
            limits(['A', 'A'])

    def test_fingerprint_excludes_page_cuts_and_transport_order(self):
        state = ready()
        reordered = fixture('mixed-casts')['casts']
        split = set_casts(reordered[2:])
        split['pages']['second'] = batch({'page': 'second', 'casts': [*reordered[:2], reordered[-1]]}, ['A', 'B'])
        summary = observe(state)
        self.assertEqual(observe(split)['fingerprint'], summary['fingerprint'])
        self.assertEqual(page_manifest(split)['unique_casts'], 11)
        self.assertEqual(page_manifest(split)['repeated_casts'], ['b-cast-6'])
        self.assertEqual(observe(split, 'A')['lines'][0]['loss_totals'], {'old': '5', 'new': '0'})
        self.assertEqual(len(cast_rows(split)), 11)

    def test_cross_page_conflict_and_retransmission(self):
        state = ready()
        same = fixture('mixed-casts')
        self.assertFalse(immutable_page(state, same)[1])
        different = {'page': 'other', 'casts': [{**same['casts'][0], 'new': '2'}]}
        with self.assertRaisesRegex(YardError, 'conflicting cast across'):
            immutable_page(state, different)
        different['casts'][0]['new'] = '0'
        self.assertTrue(immutable_page(state, different)[1])
        self.assertEqual(split_record(state, 'a-cast-1')['pages'], ['shift-start'])

    def test_lines_with_no_pairs_are_kept(self):
        state = set_casts([cast()])
        self.assertEqual(line_inventory(state)[1], {'line': 'B', 'named_moulds': 0, 'casts': 0,
                                                   'complete_pairs': 0})
        with self.assertRaisesRegex(YardError, 'not registered'):
            batch({'page': 'p', 'casts': [cast(line='C')]}, ['A', 'B'])
