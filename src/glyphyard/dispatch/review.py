"""Inspect an installed decision against current evidence without applying it."""
import hashlib
import json

from ..specimens import YardError, ident
from .routing import build_plan, peek, routes_by_edition


def artifact_id(artifact):
    encoded = json.dumps(artifact, sort_keys=True, ensure_ascii=True, separators=(',', ':'))
    return hashlib.sha256(encoded.encode('ascii')).hexdigest()


def installed(state):
    active = state['plan']
    return {'yard': state['yard'], 'mode': active['mode'] if active else None,
            'artifact': artifact_id(active) if active else None,
            'epoch': active['epoch'] if active else None, 'lines_by_edition': routes_by_edition(state)}


def delta(state):
    active = state['plan']
    if not active:
        return {'present': False, 'changes': [], 'current_epoch': len(state['links'])}
    hypothetical = build_plan(state, active['mode'])
    changed = []
    for line, original in sorted(active['route'].items()):
        replacement = hypothetical['route'][line]
        if original != replacement:
            changed.append({'line': line, 'activated': original, 'supported_now': replacement})
    return {'present': True, 'activated_epoch': active['epoch'],
            'current_epoch': hypothetical['epoch'], 'changes': changed}


def group_fit(state, requested):
    if not isinstance(requested, list) or not requested:
        raise YardError("inspection needs at least one line")
    lines = sorted(set(map(ident, requested)))
    if not set(lines) <= set(state['lines']):
        raise YardError("line is not registered")
    report = [peek(state, line) for line in lines]
    editions = sorted({entry['edition'] for entry in report})
    return {'lines': report, 'editions': editions, 'single_dictionary': len(editions) == 1}


def eligible_reuse(state, artifact):
    from .routing import accept_plan

    approved = accept_plan(state, artifact)
    current = state['plan']
    already = current == approved
    can_pair = len(set(approved['route'].values())) == 1
    return {'artifact': artifact_id(approved), 'already_activated': already,
            'single_dictionary': can_pair, 'epoch': approved['epoch']}


def planned_switches(state, candidate):
    from .routing import shape_plan

    route = shape_plan(state, candidate)
    rows = []
    for line, target in sorted(route.items()):
        current = peek(state, line)['edition']
        if current != target:
            rows.append({'line': line, 'from': current, 'to': target})
    return {'changes': rows, 'candidate_epoch': candidate['epoch'],
            'same_epoch': len(state['links']) == candidate['epoch']}


def next_decisions(state):
    current = state['plan']
    selected = current['mode'] if current else 'local'
    target = build_plan(state, selected)
    explained = []
    for row in target['proof']['lines']:
        line = row['line']
        explained.append({'line': line, 'currently_issued': peek(state, line)['edition'],
                          'candidate': target['route'][line], 'tail': row['tail'],
                          'supports_promotion': row['eligible']})
    return {'mode': selected, 'epoch': target['epoch'], 'lines': explained}


def routing_fingerprint(state):
    seen = {line: peek(state, line)['edition'] for line in state['lines']}
    return {'routes': seen, 'digest': artifact_id(seen), 'epoch': len(state['links'])}
