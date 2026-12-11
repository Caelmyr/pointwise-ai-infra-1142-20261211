"""Evidence must follow independent mould roots, not the number of casts."""
from fractions import Fraction
from unittest import TestCase

from glyphyard.specimens.casts import YardError
from glyphyard.trial.compare import exchange_tail, report, report_line, root_contributions
from glyphyard.trial.docket import decision_table

from support import cast, fixture, ready, set_casts


class TestRootEvidence(TestCase):
    def test_mixed_fixture_only_line_with_five_roots_is_supported(self):
        state = ready('mixed')
        rows = {item['line']: item for item in report(state)['lines']}
        self.assertEqual(rows['A']['roots'], 5)
        self.assertEqual(rows['A']['units'], 5)
        self.assertEqual(rows['A']['tail'], '1/32')
        self.assertTrue(rows['A']['eligible'])
        # B's six improvements come from a single physical mould: one unit.
        self.assertEqual(rows['B']['casts'], 6)
        self.assertEqual(rows['B']['roots'], 1)
        self.assertEqual(rows['B']['units'], 1)
        self.assertEqual(rows['B']['tail'], '1/2')
        self.assertFalse(rows['B']['eligible'])
        self.assertEqual(rows['B']['delta'], '1')
        detail = rows['B']['root_detail'][0]
        self.assertEqual(detail, {'root': 'b1', 'moulds': ['b1'], 'casts': 6, 'contribution': '1'})

    def test_independent_fixture_keeps_original_supported_lines(self):
        state = ready('independent')
        rows = report(state)['lines']
        self.assertEqual([(item['roots'], item['tail'], item['eligible']) for item in rows],
                         [(5, '1/32', True), (6, '1/64', True)])

    def test_adding_casts_of_a_known_mould_cannot_manufacture_evidence(self):
        state = set_casts([cast('c1', root='r', old='2', new='0'),
                           cast('c2', root='r', old='2', new='0'),
                           cast('c3', root='r', old='2', new='0')])
        result = report_line(state, 'A')
        self.assertEqual((result['casts'], result['roots'], result['units']), (3, 1, 1))
        self.assertEqual(result['tail'], '1/2')
        self.assertFalse(result['eligible'])

    def test_a_new_independent_mould_adds_one_exchangeable_unit(self):
        state = set_casts([cast('c1', root='r1', old='1', new='0'),
                           cast('c2', root='r1', old='1', new='0'),
                           cast('c3', root='r2', old='1', new='0')])
        result = report_line(state, 'A')
        self.assertEqual(result['roots'], 2)
        self.assertEqual(result['units'], 2)
        self.assertEqual(result['tail'], '1/4')
        by_root = {item['root']: item for item in root_contributions(state, 'A')}
        self.assertEqual(by_root['r1']['casts'], 2)
        self.assertEqual(by_root['r2']['casts'], 1)

    def test_root_contribution_is_the_average_improvement_of_its_casts(self):
        state = set_casts([cast('c1', root='r1', old='3', new='0'),
                           cast('c2', root='r1', old='1', new='0'),
                           cast('c3', root='r2', old='1', new='0')])
        detail = {item['root']: item for item in root_contributions(state, 'A')}
        self.assertEqual(detail['r1']['contribution'], Fraction(2))
        self.assertEqual(detail['r2']['contribution'], Fraction(1))
        result = report_line(state, 'A')
        self.assertEqual(result['delta'], '3')
        self.assertEqual(result['tail'], '1/4')

    def test_zero_average_root_gives_no_direction_but_stays_listed(self):
        state = set_casts([cast('c1', root='r1', old='2', new='0'),
                           cast('c2', root='r1', old='0', new='2'),
                           cast('c3', root='r2', old='1', new='0')])
        result = report_line(state, 'A')
        self.assertEqual(result['roots'], 2)
        self.assertEqual(result['units'], 1)
        self.assertEqual(result['tail'], '1/2')
        self.assertEqual(result['delta'], '1')
        self.assertFalse(result['eligible'])

    def test_wrong_direction_never_qualifies_even_with_many_roots(self):
        state = set_casts([cast(f'c{i}', root=f'r{i}', old='0', new='1') for i in range(1, 6)])
        result = report_line(state, 'A')
        self.assertEqual(result['units'], 5)
        self.assertEqual(result['tail'], '1')
        self.assertFalse(result['eligible'])
        self.assertEqual(decision_table(state)['lines'][0]['reason'], 'wrong-direction')

    def test_threshold_needs_five_independent_positive_roots(self):
        four = set_casts([cast(f'c{i}', root=f'r{i}', old='1', new='0') for i in range(1, 5)])
        self.assertFalse(report_line(four, 'A')['eligible'])
        self.assertEqual(report_line(four, 'A')['tail'], '1/16')
        five = set_casts([cast(f'c{i}', root=f'r{i}', old='1', new='0') for i in range(1, 6)])
        self.assertTrue(report_line(five, 'A')['eligible'])
        self.assertEqual(report_line(five, 'A')['tail'], '1/32')

    def test_transitive_same_source_declaration_collapses_aliases(self):
        state = set_casts([cast(name, root=name, old='1', new='0')
                           for name in ('ma', 'mb', 'mc', 'md', 'me')])
        state['links'] = [{'left': 'ma', 'right': 'mb', 'record': 'l1'},
                          {'left': 'mb', 'right': 'mc', 'record': 'l2'}]
        result = report_line(state, 'A')
        self.assertEqual(result['roots'], 3)
        self.assertEqual(result['units'], 3)
        self.assertEqual(result['tail'], '1/8')
        merged = result['root_detail'][0]
        self.assertEqual(merged['root'], 'ma')
        self.assertEqual(merged['moulds'], ['ma', 'mb', 'mc'])

    def test_same_root_on_two_lines_is_compared_independently_per_line(self):
        state = set_casts([cast('a1', line='A', root='r', old='1', new='0'),
                           cast('a2', line='A', root='r', old='1', new='0'),
                           cast('b1', line='B', root='r', old='1', new='0')])
        for item in report(state)['lines']:
            self.assertEqual(item['roots'], 1)
            self.assertEqual(item['units'], 1)
            self.assertEqual(item['tail'], '1/2')
            self.assertFalse(item['eligible'])

    def test_duplicate_pages_and_retransport_do_not_change_evidence(self):
        state = set_casts([cast('g', root='r1'), cast('h', root='r2')])
        state['pages']['duplicate'] = {'page': 'duplicate', 'casts': [cast('g', root='r1')]}
        result = report_line(state, 'A')
        self.assertEqual(result['casts'], 2)
        self.assertEqual(result['roots'], 2)
        self.assertEqual(result['tail'], '1/4')

    def test_exact_tail_matches_full_enumeration_for_averaged_roots(self):
        from itertools import product
        state = set_casts([cast('a1', root='r1', old='3', new='0'),
                           cast('a2', root='r1', old='1', new='0'),
                           cast('b1', root='r2', old='0', new='2'),
                           cast('c1', root='r3', old='5', new='1')])
        values = [item['contribution'] for item in root_contributions(state, 'A')]
        observed = sum(values)
        universe = list(product((-1, 1), repeat=len(values)))
        upper = [signs for signs in universe
                 if sum(v * sign for v, sign in zip(values, signs)) >= observed]
        self.assertEqual(exchange_tail(values), Fraction(len(upper), len(universe)))
        self.assertEqual(report_line(state, 'A')['tail'], str(Fraction(len(upper), len(universe))))
