from copy import deepcopy
from unittest import TestCase

from glyphyard.dispatch.review import artifact_id, delta, eligible_reuse, group_fit, installed, planned_switches
from glyphyard.dispatch.routing import accept_plan, active_edition, build_plan, editions, peek, shape_plan
from glyphyard.specimens.casts import YardError

from support import fixture, ready


class TestDispatch(TestCase):
    def test_same_report_two_executable_commitments(self):
        report = {'lines': [{'line': 'A', 'eligible': True}, {'line': 'B', 'eligible': False}]}
        self.assertEqual(editions(report, 'local'), {'A': 'new', 'B': 'old'})
        self.assertEqual(editions(report, 'fleet'), {'A': 'old', 'B': 'old'})
        with self.assertRaisesRegex(YardError, 'unknown plan mode'):
            editions(report, 'alternate')

    def test_artifact_stable_to_mapping_key_order(self):
        state = ready('independent')
        program = build_plan(state, 'fleet')
        reversed_keys = {key: program[key] for key in reversed(list(program))}
        self.assertEqual(artifact_id(program), artifact_id(reversed_keys))
        self.assertEqual(accept_plan(state, reversed_keys), program)
        self.assertEqual(program['route'], {'A': 'new', 'B': 'new'})

    def test_candidate_shape_and_scoped_basis(self):
        state = ready('independent')
        plan = build_plan(state)
        with self.assertRaisesRegex(YardError, 'another yard'):
            shape_plan(state, {**plan, 'yard': 'other'})
        with self.assertRaisesRegex(YardError, 'invalid plan epoch'):
            shape_plan(state, {**plan, 'epoch': False})
        with self.assertRaisesRegex(YardError, 'each registered line'):
            shape_plan(state, {**plan, 'route': {'A': 'new'}})
        with self.assertRaisesRegex(YardError, 'unsupported dictionary'):
            shape_plan(state, {**plan, 'route': {'A': 'new', 'B': 'other'}})

    def test_exact_proof_not_just_expected_routes_required_for_activation(self):
        state = ready()
        plan = build_plan(state)
        edited = deepcopy(plan)
        edited['proof']['lines'][0]['tail'] = '1/1024'
        with self.assertRaisesRegex(YardError, 'does not agree'):
            accept_plan(state, edited)
        # Mixed evidence leaves B on the old dictionary, so the local route
        # itself is split; the independent case is the single-dictionary plan.
        self.assertFalse(eligible_reuse(state, plan)['single_dictionary'])
        independent = build_plan(ready('independent'))
        self.assertTrue(eligible_reuse(ready('independent'), independent)['single_dictionary'])
        self.assertFalse(eligible_reuse(state, plan)['already_activated'])

    def test_previous_export_cannot_activate_after_mould_declaration(self):
        state = ready()
        state['plan'] = build_plan(state)
        state['links'] = [fixture('merge-alpha')]
        with self.assertRaisesRegex(YardError, 'does not agree'):
            accept_plan(state, state['plan'])
        current = build_plan(state)
        self.assertEqual(current['epoch'], 1)
        self.assertEqual(delta(state)['current_epoch'], 1)
        self.assertEqual(eligible_reuse(state, current)['epoch'], 1)

    def test_installed_view_and_fallback_without_plan(self):
        state = ready()
        self.assertEqual(active_edition(state, 'A'), 'old')
        self.assertEqual(installed(state)['lines_by_edition'], {'old': ['A', 'B']})
        # B's six casts share one mould root, so only A earns the new dictionary.
        target = build_plan(state)
        self.assertEqual(planned_switches(state, target)['changes'],
                         [{'line': 'A', 'from': 'old', 'to': 'new'}])
        state['plan'] = target
        self.assertEqual(peek(state, 'A')['edition'], 'new')
        self.assertFalse(group_fit(state, ['B', 'A'])['single_dictionary'])
        independent = ready('independent')
        independent['plan'] = build_plan(independent)
        self.assertTrue(group_fit(independent, ['B', 'A'])['single_dictionary'])
        with self.assertRaisesRegex(YardError, 'not registered'):
            group_fit(state, ['B', 'D'])

    def test_supported_line_gap_cannot_be_filled_by_smuggling_other_yard_plan(self):
        from support import cast, set_casts
        cold = set_casts([cast()])
        art = build_plan(cold, 'local')
        self.assertEqual(art['route'], {'A': 'old', 'B': 'old'})
        other = build_plan(ready('independent'), 'local')
        with self.assertRaisesRegex(YardError, 'does not agree'):
            accept_plan(cold, other)
        self.assertEqual(peek(cold, 'B')['evidence_epoch'], 0)
        self.assertIsNone(peek(cold, 'B')['activated_epoch'])

    def test_offline_decision_report_distinguishes_staged_and_active_plan(self):
        from glyphyard.dispatch.review import next_decisions, routing_fingerprint
        state = ready('independent')
        view = next_decisions(state)
        self.assertTrue(all(row['currently_issued'] == 'old' for row in view['lines']))
        self.assertTrue(all(row['candidate'] == 'new' for row in view['lines']))
        first = routing_fingerprint(state)['digest']
        self.assertEqual(state['plan'], None)
        state['plan'] = build_plan(state)
        self.assertNotEqual(routing_fingerprint(state)['digest'], first)
