"""Selection, validation and activation of dictionary plans."""
from ..specimens import YardError, fields
from ..trial import report


def editions(results, mode):
    gains = {row['line']: row['eligible'] for row in results['lines']}
    if mode == 'fleet':
        benefit = all(gains.values())
        return {line: 'new' if benefit else 'old' for line in gains}
    if mode == 'local':
        return {line: 'new' if adequate else 'old' for line, adequate in gains.items()}
    raise YardError("unknown plan mode")


def build_plan(state, mode='local'):
    proof = report(state)
    return {'yard': state['yard'], 'epoch': proof['epoch'], 'mode': mode,
            'route': editions(proof, mode), 'proof': proof}


def accept_plan(state, raw):
    shape_plan(state, raw)
    if raw != build_plan(state, raw['mode']):
        raise YardError("plan does not agree with current comparison")
    return raw


def active_edition(state, line):
    if state['plan'] is None:
        return 'old'
    return state['plan']['route'][line]


def peek(state, line):
    from ..specimens import ident

    checked = ident(line)
    if checked not in state['lines']:
        raise YardError("line is not registered")
    active = active_edition(state, checked)
    selected = state['plan']
    return {'line': checked, 'edition': active,
            'activated_epoch': selected['epoch'] if selected else None,
            'evidence_epoch': len(state['links'])}


def routes_by_edition(state):
    values = {'old': [], 'new': []}
    for line in state['lines']:
        values[active_edition(state, line)].append(line)
    return {edition: lines for edition, lines in values.items() if lines}


def shape_plan(state, artifact):
    fields(artifact, {'yard', 'epoch', 'mode', 'route', 'proof'})
    if artifact['yard'] != state['yard']:
        raise YardError("plan is for another yard")
    if type(artifact['epoch']) is not int or artifact['epoch'] < 0:
        raise YardError("invalid plan epoch")
    route = artifact['route']
    if not isinstance(route, dict) or set(route) != set(state['lines']):
        raise YardError("dispatch must specify each registered line")
    if any(code not in ('old', 'new') for code in route.values()):
        raise YardError("plan has unsupported dictionary")
    if artifact['mode'] not in ('local', 'fleet'):
        raise YardError("unknown plan mode")
    fields(artifact['proof'], {'yard', 'epoch', 'lines'})
    if artifact['proof']['yard'] != artifact['yard'] or artifact['proof']['epoch'] != artifact['epoch']:
        raise YardError("plan proof refers to a different issuance")
    recorded = artifact['proof']['lines']
    if not isinstance(recorded, list) or any(not isinstance(row, dict) for row in recorded):
        raise YardError("invalid plan proof")
    names = [row.get('line') for row in recorded]
    if names != state['lines']:
        raise YardError("plan proof must cover each line in order")
    return route
