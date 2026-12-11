"""Provenance of accepted same-mould declarations."""
from collections import deque

from ..specimens import YardError, cast_rows, fields, ident
from .moulds import register, roots


def names(state):
    return {item['mould'] for item in cast_rows(state)}


def propose(state, data):
    available = names(state)
    proposed, fresh = register(data, available, state['links'])
    original = roots(available, state['links'])
    new = roots(available, [*state['links'], proposed]) if fresh else original
    touched = sorted({original[proposed['left']], original[proposed['right']]})
    impacted = sorted({row['line'] for row in cast_rows(state) if original[row['mould']] in touched})
    return {'record': proposed, 'fresh': fresh, 'before_roots': touched,
            'after_root': new[proposed['left']], 'affected_lines': impacted}


def declaration(state, key):
    sought = ident(key)
    for index, link in enumerate(state['links'], 1):
        if link['record'] == sought:
            return {'epoch': index, **link}
    raise YardError("unknown mould declaration")


def witness(state, endpoints):
    fields(endpoints, {'left', 'right'})
    left, right = ident(endpoints['left']), ident(endpoints['right'])
    available = names(state)
    if left not in available or right not in available:
        raise YardError("unknown mould in witness query")
    edges = {name: [] for name in available}
    for decl in state['links']:
        a, b, note = decl['left'], decl['right'], decl['record']
        edges[a].append((b, note))
        edges[b].append((a, note))
    trail = {left: None}
    queue = deque([left])
    while queue and right not in trail:
        item = queue.popleft()
        for neighbor, note in sorted(edges[item]):
            if neighbor not in trail:
                trail[neighbor] = (item, note)
                queue.append(neighbor)
    if right not in trail:
        return {'same': False, 'records': []}
    steps = []
    cursor = right
    while trail[cursor] is not None:
        cursor, record = trail[cursor]
        steps.append(record)
    return {'same': True, 'records': list(reversed(steps))}


def line_overlap(state):
    grouped = {row['cast']: row for row in cast_rows(state)}
    current = roots({item['mould'] for item in grouped.values()}, state['links'])
    represented = {}
    for line in state['lines']:
        represented[line] = {current[row['mould']] for row in grouped.values() if row['line'] == line}
    shared = []
    for left, line in enumerate(state['lines']):
        for right in state['lines'][left + 1:]:
            intersection = sorted(represented[line] & represented[right])
            if intersection:
                shared.append({'lines': [line, right], 'roots': intersection})
    return {'roots_per_line': {name: len(items) for name, items in represented.items()}, 'shared': shared}


def root_history(state, name):
    key = ident(name)
    available = names(state)
    if key not in available:
        raise YardError("mould is not registered")
    lineage = [{'epoch': 0, 'root': key}]
    for i in range(1, len(state['links']) + 1):
        resolved = roots(available, state['links'][:i])
        previous = lineage[-1]['root']
        if previous != resolved[key]:
            lineage.append({'epoch': i, 'root': resolved[key],
                            'record': state['links'][i - 1]['record']})
    return {'mould': key, 'history': lineage}


def member_partition(state, line):
    checked = ident(line)
    if checked not in state['lines']:
        raise YardError("line is not registered")
    available = names(state)
    root_of = roots(available, state['links'])
    by_root = {}
    for row in cast_rows(state):
        if row['line'] == checked:
            bucket = by_root.setdefault(root_of[row['mould']], {'moulds': set(), 'casts': []})
            bucket['casts'].append(row['cast'])
            bucket['moulds'].add(row['mould'])
    return [{'root': root, 'moulds': sorted(data['moulds']), 'casts': data['casts']}
            for root, data in sorted(by_root.items())]
