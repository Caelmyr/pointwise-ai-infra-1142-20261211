from unittest import TestCase

from glyphyard.cohort.declarations import declaration, line_overlap, member_partition, propose, root_history, witness
from glyphyard.cohort.moulds import groups, register, roots, tagged_members
from glyphyard.specimens.casts import YardError

from support import cast, fixture, ready, set_casts


class TestCohort(TestCase):
    def test_transitive_links_are_order_invariant(self):
        docs = [{'left': 'b', 'right': 'c'}, {'left': 'a', 'right': 'b'}]
        self.assertEqual(roots({'a', 'b', 'c', 'd'}, docs),
                         {'a': 'a', 'b': 'a', 'c': 'a', 'd': 'd'})
        self.assertEqual(roots({'a', 'b', 'c'}, docs[::-1]),
                         {'a': 'a', 'b': 'a', 'c': 'a'})

    def test_mould_alias_event_is_idempotent_when_endpoints_swap(self):
        initial = fixture('merge-alpha')
        registered, fresh = register(initial, {'a1', 'a2'}, [])
        self.assertTrue(fresh)
        reversed_event = {**initial, 'left': 'a2', 'right': 'a1'}
        self.assertEqual(register(reversed_event, {'a1', 'a2'}, [registered]), (registered, False))
        with self.assertRaisesRegex(YardError, 'conflicts'):
            register({**initial, 'right': 'a3'}, {'a1', 'a2', 'a3'}, [registered])

    def test_corrupt_or_redundant_new_mould_claims_are_rejected(self):
        good = fixture('merge-alpha')
        with self.assertRaisesRegex(YardError, 'known moulds'):
            register({**good, 'right': 'ghost'}, {'a1', 'a2'}, [])
        with self.assertRaisesRegex(YardError, 'same known root'):
            register({**good, 'record': 'redundant'}, {'a1', 'a2'}, [good])

    def test_merge_preview_names_affected_lines_but_is_pure(self):
        state = ready()
        view = propose(state, {'left': 'b1', 'right': 'a1', 'record': 'common'})
        self.assertEqual(view['affected_lines'], ['A', 'B'])
        self.assertEqual(view['before_roots'], ['a1', 'b1'])
        self.assertEqual(state['links'], [])
        state['links'].append(view['record'])
        self.assertEqual(line_overlap(state)['shared'], [{'lines': ['A', 'B'], 'roots': ['a1']}])
        self.assertEqual(tagged_members(state, 'b1')['line_counts'], {'A': 1, 'B': 6})

    def test_witness_reads_only_actual_chain(self):
        state = set_casts([cast('a', root='a'), cast('b', root='b'), cast('c', root='c'), cast('d', root='d')])
        state['links'] = [{'left': 'a', 'right': 'b', 'record': 'new-1'},
                          {'left': 'b', 'right': 'c', 'record': 'new-2'}]
        self.assertEqual(witness(state, {'left': 'c', 'right': 'a'}),
                         {'same': True, 'records': ['new-2', 'new-1']})
        self.assertEqual(witness(state, {'left': 'c', 'right': 'd'}), {'same': False, 'records': []})
        self.assertEqual(declaration(state, 'new-2')['epoch'], 2)

    def test_same_mould_dual_lines_keeps_each_lane_cast_identity(self):
        state = set_casts([cast('one', line='A', root='r'), cast('two', line='B', root='r')])
        self.assertEqual(groups(state)[0]['line_counts'], {'A': 1, 'B': 1})
        self.assertEqual(member_partition(state, 'B'), [{'root': 'r', 'moulds': ['r'], 'casts': ['two']}])
        self.assertEqual(root_history(state, 'r'), {'mould': 'r', 'history': [{'epoch': 0, 'root': 'r'}]})

    def test_root_history_keeps_multiple_revisions_and_unrelated_group(self):
        state = set_casts([cast('a', root='a'), cast('b', root='b'), cast('c', root='c'),
                           cast('d', root='d')])
        state['links'] = [{'left': 'b', 'right': 'c', 'record': 'bc'},
                          {'left': 'a', 'right': 'b', 'record': 'ab'}]
        view = root_history(state, 'c')['history']
        self.assertEqual(view, [{'epoch': 0, 'root': 'c'}, {'epoch': 1, 'root': 'b', 'record': 'bc'},
                                {'epoch': 2, 'root': 'a', 'record': 'ab'}])
        self.assertEqual(root_history(state, 'd')['history'], [{'epoch': 0, 'root': 'd'}])
        self.assertEqual(len(groups(state)), 2)
        with self.assertRaisesRegex(YardError, 'is not registered'):
            root_history(state, 'lost')
