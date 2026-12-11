from fractions import Fraction
from unittest import TestCase

from glyphyard.specimens.casts import YardError
from glyphyard.trial.compare import exchange_tail, rank_spread, report, report_line
from glyphyard.trial.docket import attainable, candidate_cases, compare_reports, decision_table, sensitivity

from support import cast, ready, set_casts


class TestTrial(TestCase):
    def test_tail_includes_exact_equal_null_draws(self):
        self.assertEqual(exchange_tail([Fraction(3), Fraction(-1), Fraction(2)]), Fraction(1, 4))
        self.assertEqual(exchange_tail([Fraction(3), Fraction(-3)]), Fraction(3, 4))
        self.assertEqual(exchange_tail([]), 1)

    def test_nonzero_positive_direction_is_required(self):
        state = set_casts([cast('tie', old='3', new='3'), cast('bad', old='1/2', new='2')])
        report = report_line(state, 'A')
        self.assertFalse(report['eligible'])
        self.assertEqual(report['units'], 1)
        self.assertEqual(report['tail'], '1')
        self.assertEqual(decision_table(state)['lines'][0]['reason'], 'wrong-direction')

    def test_independent_normal_example_and_threshold(self):
        state = ready('independent')
        rows = report(state)['lines']
        self.assertEqual([item['tail'] for item in rows], ['1/32', '1/64'])
        self.assertTrue(all(item['eligible'] for item in rows))
        self.assertFalse(attainable(4)['can_reach_limit'])
        self.assertTrue(attainable(5)['can_reach_limit'])

    def test_equal_cast_ids_from_different_pages_do_not_add_observation(self):
        state = set_casts([cast()])
        state['pages']['duplicate'] = {'page': 'duplicate', 'casts': [cast()]}
        self.assertEqual(report_line(state, 'A')['casts'], 1)
        self.assertEqual(report_line(state, 'A')['tail'], '1/2')
        self.assertEqual(report_line(state, 'B')['tail'], '1')

    def test_reference_diff_rejects_foreign_lines_and_out_of_range_tail(self):
        state = ready()
        now = report(state)
        changed_a = {**now['lines'][0], 'tail': '1/2', 'eligible': False}
        then = {'yard': 'mill', 'epoch': 0, 'lines': [changed_a, now['lines'][1]]}
        self.assertTrue(sensitivity(state, then)['changes'][0]['crossed_limit'])
        self.assertEqual(compare_reports(then, now)['changes'][0]['new_tail'], '1/32')
        with self.assertRaisesRegex(YardError, 'another yard'):
            compare_reports({**then, 'yard': 'other'}, now)
        with self.assertRaisesRegex(YardError, 'unit interval'):
            compare_reports({**then, 'lines': [{**changed_a, 'tail': '3/2'}]}, now)

    def test_selected_case_preserves_exact_pair_and_physical_identity(self):
        state = set_casts([cast('x', old='3/4', new='1/9'), cast('y', old='2', new='3')])
        self.assertEqual(candidate_cases(state, {'line': 'A', 'casts': ['x', 'x']})['observations'],
                         [{'cast': 'x', 'mould': 'r', 'paired_difference': '23/36'}])
        self.assertEqual(rank_spread(state, 'A')['minimum'], {'cast': 'y', 'delta': '-1'})
        with self.assertRaisesRegex(YardError, 'off-line'):
            candidate_cases(state, {'line': 'B', 'casts': ['x']})

    def test_fractional_null_agrees_with_enumeration_for_small_signed_sets(self):
        from itertools import product
        signed = [Fraction(7, 6), Fraction(-2, 3), Fraction(5, 6), Fraction(-1, 3)]
        observed = sum(signed)
        universe = list(product((-1, 1), repeat=len(signed)))
        upper = [signs for signs in universe if sum(v * sign for v, sign in zip(signed, signs)) >= observed]
        self.assertEqual(exchange_tail(signed), Fraction(len(upper), len(universe)))
        scaled = [value * 17 for value in signed]
        self.assertEqual(exchange_tail(signed), exchange_tail(scaled))

    def test_descriptive_direction_preserves_line_with_no_rows(self):
        from glyphyard.trial.docket import recorded_directions
        state = set_casts([cast('good', old='1'), cast('worse', old='0', new='1'), cast('same', old='0')])
        self.assertEqual(recorded_directions(state),
                         [{'line': 'A', 'improved': 1, 'degraded': 1, 'same': 1},
                          {'line': 'B', 'improved': 0, 'degraded': 0, 'same': 0}])
        self.assertEqual(decision_table(state, 'B')['lines'][0]['reason'], 'no-shift')
        with self.assertRaisesRegex(YardError, 'not registered'):
            decision_table(state, 'C')
