from copy import deepcopy
from unittest import TestCase

from glyphyard.marking.archive import decode_order, inspect_pallet, pallet_manifest, read_back_line, shelf, signed_positions
from glyphyard.marking.slips import geometric_order, pallet, read_mark, read_pallet, single
from glyphyard.specimens.casts import YardError

from support import fixture, ready


class TestMarking(TestCase):
    def setUp(self):
        self.state = ready()
        self.a = single(self.state, fixture('label-a'), 'new')
        self.b = single(self.state, fixture('label-b'), 'new')
        self.state['labels'] = {'ap': self.a, 'bp': self.b}

    def test_real_new_wire_and_old_wire_have_distinct_decoders(self):
        self.assertEqual(self.a['wire'], 'N.1-TELTUO')
        self.assertEqual(read_mark(self.a['wire'], 'new'), 'OUTLET-1')
        with self.assertRaisesRegex(YardError, 'mixed dictionaries'):
            read_mark(self.a['wire'], 'old')
        self.assertEqual(read_mark('O.OUTLET-1', 'old'), 'OUTLET-1')

    def test_pallet_file_can_be_independently_decoded_in_requested_order(self):
        doc = pallet(self.state, ['bp', 'ap'])
        self.assertEqual(read_pallet(doc), [{'order': 'bp', 'code': 'SLOT-2'},
                                           {'order': 'ap', 'code': 'OUTLET-1'}])
        self.assertEqual(pallet_manifest(doc)['edition'], 'new')
        self.assertEqual(inspect_pallet(self.state, doc)['records'][0]['line'], 'B')
        self.assertEqual(geometric_order(self.state, ['bp', 'ap'])['positions'][1]['position'], 1)

    def test_reader_rejects_a_wrong_protocol_even_for_valid_orders(self):
        self.state['labels']['bp'] = single(self.state, fixture('label-b'), 'old')
        self.assertFalse(geometric_order(self.state, ['ap', 'bp'])['dictionary_available'])
        # The pallet entry must itself refuse to combine the signed labels;
        # offline readers and the check entry keep rejecting forged documents.
        with self.assertRaisesRegex(YardError, 'do not share one dictionary'):
            pallet(self.state, ['ap', 'bp'])
        for candidate in ('old', 'new'):
            bad = {'edition': candidate, 'orders': ['ap', 'bp'],
                   'wires': [self.a['wire'], self.state['labels']['bp']['wire']]}
            with self.subTest(edition=candidate), self.assertRaisesRegex(YardError, 'mixed dictionaries'):
                read_pallet(bad)
            with self.subTest(edition=('check-' + candidate)), \
                    self.assertRaisesRegex(YardError, 'mixed dictionaries'):
                inspect_pallet(self.state, bad)
        mask = signed_positions(self.state, {'orders': ['ap', 'bp'], 'edition': 'new'})
        self.assertEqual([item['readable'] for item in mask['positions']], [True, False])

    def test_pallet_orders_must_be_distinct_and_signed(self):
        for names in (['ap'], ['ap', 'ap'], ['ap', 'missing']):
            with self.subTest(names=names), self.assertRaisesRegex(YardError, 'signed orders'):
                pallet(self.state, names)

    def test_archived_ticket_uses_its_issuance_epoch(self):
        self.state['links'] = [fixture('merge-alpha')]
        self.assertEqual(decode_order(self.state, 'ap'),
                         {'order': 'ap', 'edition': 'new', 'code': 'OUTLET-1', 'issued_epoch': 0})
        self.assertEqual(read_back_line(self.state, 'B')['labels'][0]['code'], 'SLOT-2')
        self.assertEqual(shelf(self.state, {'line': 'B', 'edition': 'old'})['count'], 0)

    def test_receiving_service_rejects_valid_wire_of_other_label(self):
        doc = pallet(self.state, ['ap', 'bp'])
        edited = deepcopy(doc)
        edited['wires'].reverse()
        self.assertEqual(read_pallet(edited)[0]['code'], 'SLOT-2')
        with self.assertRaisesRegex(YardError, 'does not match signed label'):
            inspect_pallet(self.state, edited)

    def test_shelf_zero_rows_not_given_wrong_edition_or_alias(self):
        from glyphyard.marking.archive import order_counts, verify_code
        self.assertEqual(order_counts(self.state), [{'line': 'A', 'old': 0, 'new': 1, 'total': 1},
                                                     {'line': 'B', 'old': 0, 'new': 1, 'total': 1}])
        self.assertFalse(verify_code(self.state, {'order': 'ap', 'code': 'SLOT-2'})['matches'])
        with self.assertRaisesRegex(YardError, 'not registered'):
            shelf(self.state, {'line': 'C', 'edition': 'new'})
        with self.assertRaisesRegex(YardError, 'unknown label edition'):
            shelf(self.state, {'line': 'A', 'edition': 'draft'})

    def test_standalone_reader_rejects_incomplete_or_repeated_order_wires(self):
        doc = pallet(self.state, ['ap', 'bp'])
        for orders in (['ap'], ['ap', 'ap']):
            with self.subTest(orders=orders), self.assertRaisesRegex(YardError, 'distinct'):
                read_pallet({**doc, 'orders': orders})
        with self.assertRaisesRegex(YardError, 'do not correspond'):
            read_pallet({**doc, 'wires': [doc['wires'][0]]})
        with self.assertRaisesRegex(YardError, 'needs text'):
            read_pallet({**doc, 'wires': [doc['wires'][0], None]})
