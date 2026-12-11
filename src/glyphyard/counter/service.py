"""Real workshop commands issued from the counter or local service."""
from ..cohort import groups, register, roots, tagged_members
from ..cohort import declaration, line_overlap, member_partition, names, propose, root_history, witness
from ..dispatch import accept_plan, active_edition, build_plan, peek
from ..dispatch import delta, eligible_reuse, group_fit, installed, next_decisions, planned_switches, routing_fingerprint
from ..marking import decode_order, inspect_pallet, order_counts, pallet_manifest, read_back_line, retained, same_request, shelf, signed_positions, verify_code
from ..marking import formats, geometric_order, pallet, read_pallet, single
from ..registry import activity_since, audit, append_event, first_issue, history
from ..registry import active_link_events, describe, freeze_check, running_issuance
from ..specimens import YardError, cast_rows, fields, ident, immutable_page, limits, split_record
from ..specimens import line_inventory, observe, page_manifest
from ..trial import report
from ..trial import attainable, candidate_cases, compare_reports, decision_table, recorded_directions, sensitivity


def reconcile_plan(state):
    """Rebuild the deployed commitment from current evidence after a merge.

    A same-source declaration can invalidate previously accepted evidence.
    Existing labels stay signed on their original dictionary and replay byte
    for byte, while the active route is reconciled so the next label follows
    evidence that is still valid, without a manual activation step.
    """
    active = state['plan']
    if active is None:
        return None
    refreshed = build_plan(state, active['mode'])
    state['plan'] = refreshed
    append_event(state, 'activate', refreshed['epoch'])
    return refreshed


class Yard:
    def __init__(self, book):
        self.book = book

    def act(self, yard, action, data=None):
        ident(yard)
        if action == 'decode':
            return read_pallet(data)
        if action == 'pallet-manifest':
            return pallet_manifest(data)
        writes = {'open', 'feed', 'freeze', 'merge', 'activate', 'label'}
        with self.book.open(yard, write=action in writes) as state:
            if action == 'open':
                if state['lines']:
                    raise YardError("yard already exists")
                state['lines'] = limits(data)
                append_event(state, action, state['lines'])
                return state['lines']
            if not state['lines']:
                raise YardError("yard is not registered")
            if action == 'status':
                return state
            if action == 'feed':
                if state['frozen']:
                    raise YardError("cast scans are frozen")
                new, added = immutable_page(state, data)
                if added:
                    page = new['page']
                    state['pages'][page] = new
                    append_event(state, action, page)
                return new
            if action == 'freeze':
                if not state['pages']:
                    raise YardError("need at least one observed cast to freeze")
                if not state['frozen']:
                    state['frozen'] = True
                    seal = observe(state)
                    append_event(state, action, {'fingerprint': seal['fingerprint'], 'casts': len(cast_rows(state))})
                return {'frozen': True}
            if action in ('observe', 'cast', 'journal', 'audit', 'snapshot', 'freeze-check', 'pages', 'inventory'):
                return self.inspect(state, action, data)
            if not state['frozen']:
                raise YardError("freeze cast scans first")
            if action == 'stat':
                return report(state)
            if action == 'plan':
                return build_plan(state) if data is None else build_plan(state, data)
            if action == 'activate':
                artifact = accept_plan(state, data)
                if state['plan'] != artifact:
                    state['plan'] = artifact
                    append_event(state, action, artifact['epoch'])
                return artifact
            if action in ('merge', 'moulds'):
                known = names(state)
                if action == 'moulds':
                    return roots(known, state['links'])
                record, added = register(data, known, state['links'])
                if added:
                    state['links'].append(record)
                    append_event(state, action, record['record'])
                    reconcile_plan(state)
                return record
            if action == 'label':
                fields(data, {'order', 'line', 'code'})
                line = ident(data['line'])
                if line not in state['lines']:
                    raise YardError("label line is not registered")
                slip = single(state, data, active_edition(state, line))
                old = state['labels'].get(slip['order'])
                if old is not None:
                    return same_request(old, slip)
                state['labels'][slip['order']] = slip
                append_event(state, action, slip['order'])
                return slip
            if action == 'pallet':
                return pallet(state, data)
            return self.inspect(state, action, data)

    @staticmethod
    def inspect(state, action, data):
        read_only = {'audit': audit, 'snapshot': describe, 'freeze-check': freeze_check,
                     'line-overlap': line_overlap, 'groups': groups, 'installed': installed,
                     'route-delta': delta, 'order-counts': order_counts, 'inventory': line_inventory,
                     'candidate': next_decisions, 'route-key': routing_fingerprint,
                     'directions': recorded_directions, 'issued': running_issuance}
        if action in read_only:
            return read_only[action](state)
        selection = {'observe': observe, 'cast': split_record, 'journal': history,
                     'merge-preview': propose, 'witness': witness, 'group': tagged_members,
                     'declaration': declaration, 'link-log': active_link_events,
                     'decision': decision_table, 'case': candidate_cases, 'route': peek,
                     'group-fit': group_fit, 'plan-check': eligible_reuse, 'receipt': retained,
                     'read-label': decode_order, 'pallet-check': inspect_pallet,
                     'positions': geometric_order, 'verify-code': verify_code, 'shelf': shelf,
                     'mould-history': root_history, 'partition': member_partition,
                     'read-line': read_back_line, 'signed-positions': signed_positions,
                     'plan-switches': planned_switches, 'pages': page_manifest,
                     'issue-event': first_issue, 'since': activity_since}
        if action in selection:
            return selection[action](state, data)
        if action == 'formats':
            return formats()
        if action == 'resolution':
            return attainable(data)
        if action == 'stat-diff':
            return compare_reports(data, report(state))
        if action == 'stat-sensitivity':
            return sensitivity(state, data)
        raise YardError("unknown yard action")
