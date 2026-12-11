"""Paired comparison with exchangeability defined by physical mould roots.

Casts keep their physical identity, line, mould and both edition losses. Only
mutually independent mould roots can be exchanged between the two dictionary
readings; every cast sharing one physical root is exchanged together. Within a
line each root contributes its average improvement and every root counts once.
Roots whose average improvement is zero provide no direction evidence.
"""
from collections import Counter, defaultdict
from fractions import Fraction

from ..cohort.moulds import roots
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


def line_rows(state, line):
    return [item for item in cast_rows(state) if item['line'] == line]


def root_contributions(state, line):
    """Average old-minus-new improvement per independent root on one line.

    Casts sharing a mould root are one exchangeable unit: their paired
    improvements are averaged, so adding another cast of a known mould cannot
    manufacture new evidence, while a new independent mould adds a root.
    """
    rows = line_rows(state, line)
    all_moulds = {item['mould'] for item in cast_rows(state)}
    root_of = roots(all_moulds, state['links'])
    grouped = defaultdict(list)
    for item in rows:
        grouped[root_of[item['mould']]].append(loss(item['old']) - loss(item['new']))
    result = []
    for name in sorted(grouped):
        deltas = grouped[name]
        average = sum(deltas, Fraction(0)) / len(deltas)
        result.append({'root': name, 'moulds': sorted({item['mould'] for item in rows
                                                        if root_of[item['mould']] == name}),
                       'casts': len(deltas), 'contribution': average})
    return result


def report_line(state, line):
    detail = root_contributions(state, line)
    effective = [item['contribution'] for item in detail if item['contribution']]
    tail = exchange_tail(effective)
    observed = sum(effective, Fraction(0))
    return {'line': line, 'casts': sum(item['casts'] for item in detail),
            'units': len(effective), 'roots': len(detail),
            'tail': str(tail), 'delta': str(observed),
            'eligible': observed > 0 and tail <= LIMIT,
            'root_detail': [{'root': item['root'], 'moulds': item['moulds'],
                             'casts': item['casts'], 'contribution': str(item['contribution'])}
                            for item in detail]}


def report(state):
    return {'yard': state['yard'], 'epoch': len(state['links']),
            'lines': [report_line(state, line) for line in state['lines']]}


def rank_spread(state, line):
    """Operational view of the original paired readings by cast."""
    rows = line_rows(state, line)
    observations = [(item['cast'], loss(item['old']) - loss(item['new'])) for item in rows]
    order = sorted(observations, key=lambda item: (item[1], item[0]))
    masses = Counter('rise' if delta > 0 else 'fall' if delta < 0 else 'tie'
                     for _, delta in order)
    if not order:
        return {'line': line, 'minimum': None, 'maximum': None, 'counts': {}}
    return {'line': line, 'minimum': {'cast': order[0][0], 'delta': str(order[0][1])},
            'maximum': {'cast': order[-1][0], 'delta': str(order[-1][1])}, 'counts': dict(masses)}
