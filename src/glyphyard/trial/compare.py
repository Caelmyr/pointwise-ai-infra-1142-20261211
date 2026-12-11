"""Existing paired comparison used when all casts were separate moulds."""
from collections import Counter
from fractions import Fraction

from ..specimens import YardError, cast_rows, loss


LIMIT = Fraction(1, 20)


def exchange_tail(values):
    observed = sum(values)
    masses = Counter({Fraction(0): 1})
    for value in values:
        amount = abs(value)
        changes = Counter()
        for signed, count in masses.items():
            changes[signed + amount] += count
            changes[signed - amount] += count
        if len(changes) > 131072:
            raise YardError("exact comparison exceeds its sum-state budget")
        masses = changes
    return Fraction(sum(count for signs, count in masses.items() if signs >= observed), 2 ** len(values))


def report_line(state, line):
    casts = [item for item in cast_rows(state) if item['line'] == line]
    improved = [loss(item['old']) - loss(item['new']) for item in casts]
    effective = [delta for delta in improved if delta]
    tail = exchange_tail(effective)
    return {'line': line, 'casts': len(casts), 'units': len(effective), 'tail': str(tail),
            'delta': str(sum(effective)), 'eligible': sum(effective) > 0 and tail <= LIMIT}


def report(state):
    return {'yard': state['yard'], 'epoch': len(state['links']),
            'lines': [report_line(state, line) for line in state['lines']]}


def rank_spread(state, line):
    """Operational view of the original paired readings by cast."""
    rows = [item for item in cast_rows(state) if item['line'] == line]
    observations = [(item['cast'], loss(item['old']) - loss(item['new'])) for item in rows]
    order = sorted(observations, key=lambda item: (item[1], item[0]))
    masses = Counter('rise' if delta > 0 else 'fall' if delta < 0 else 'tie'
                     for _, delta in order)
    if not order:
        return {'line': line, 'minimum': None, 'maximum': None, 'counts': {}}
    return {'line': line, 'minimum': {'cast': order[0][0], 'delta': str(order[0][1])},
            'maximum': {'cast': order[-1][0], 'delta': str(order[-1][1])}, 'counts': dict(masses)}
