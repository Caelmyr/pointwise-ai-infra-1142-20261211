"""Read back the yard's append-only activity within a snapshot."""
from collections import Counter

from ..specimens import YardError, ident


ACTIONS = {'open', 'feed', 'freeze', 'merge', 'activate', 'label'}


def event(state, action, subject):
    if action not in ACTIONS:
        raise YardError("unknown journal action")
    state['events'].append({'number': len(state['events']) + 1, 'action': action, 'subject': subject})


def history(state, options=None):
    if options is None:
        options = {}
    if not isinstance(options, dict) or not set(options) <= {'after', 'limit', 'action'}:
        raise YardError("history accepts after, limit and action")
    after, limit = options.get('after', 0), options.get('limit', 32)
    action = options.get('action')
    if type(after) is not int or type(limit) is not int or after < 0 or not 1 <= limit <= 128:
        raise YardError("invalid history window")
    if action is not None and ident(action) not in ACTIONS:
        raise YardError("unknown journal action")
    selected = []
    for item in state['events'][after:]:
        if action not in (None, item['action']):
            continue
        if len(selected) == limit:
            return {'items': selected, 'next_after': selected[-1]['number']}
        selected.append(item)
    return {'items': selected, 'next_after': None}


def audit(state):
    seen = Counter()
    bad = []
    for cursor, item in enumerate(state['events'], 1):
        if item['number'] != cursor or item['action'] not in ACTIONS:
            bad.append(cursor)
        seen[item['action']] += 1
    return {'yard': state['yard'], 'events': len(state['events']), 'actions': dict(seen),
            'gaps': bad, 'links': len(state['links']), 'labels': len(state['labels']),
            'counts_align': seen['merge'] == len(state['links']) and seen['label'] == len(state['labels'])}


def first_issue(state, order):
    selected = ident(order)
    for item in state['events']:
        if item['action'] == 'label' and item['subject'] == selected:
            return item
    raise YardError("order has no issuance event")


def activity_since(state, epoch):
    if type(epoch) is not int or not 0 <= epoch <= len(state['links']):
        raise YardError("unknown mould epoch")
    boundary = 0
    if epoch:
        declaration = state['links'][epoch - 1]['record']
        for item in state['events']:
            if item['action'] == 'merge' and item['subject'] == declaration:
                boundary = item['number']
                break
    activity = history(state, {'after': boundary, 'limit': 128})
    return {'epoch': epoch, 'starting_after': boundary, **activity}
