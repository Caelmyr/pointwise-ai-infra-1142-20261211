"""Read views of decision evidence for lab staff."""
from fractions import Fraction

from ..specimens import YardError, cast_rows, fields, ident, loss
from .compare import LIMIT, rank_spread, report


def decision_table(state, line=None):
    if line is not None and ident(line) not in state['lines']:
        raise YardError("line is not registered")
    audit = report(state)
    display = []
    for item in audit['lines']:
        if line not in (None, item['line']):
            continue
        if not item['units']:
            reason = 'no-shift'
        elif item['eligible']:
            reason = 'supported'
        elif Fraction(item['delta']) <= 0:
            reason = 'wrong-direction'
        else:
            reason = 'not-enough-evidence'
        display.append({**item, 'reason': reason, 'spread': rank_spread(state, item['line'])})
    return {'yard': state['yard'], 'epoch': audit['epoch'], 'threshold': str(LIMIT), 'lines': display}


def candidate_cases(state, query):
    fields(query, {'line', 'casts'})
    line = ident(query['line'])
    if line not in state['lines']:
        raise YardError("line is not registered")
    if not isinstance(query['casts'], list) or not query['casts']:
        raise YardError("comparison needs casts")
    selected = set(map(ident, query['casts']))
    records = {item['cast']: item for item in cast_rows(state) if item['line'] == line}
    if not selected <= records.keys():
        raise YardError("trial selection contains unknown or off-line cast")
    sample = []
    for key in sorted(selected):
        row = records[key]
        sample.append({'cast': key, 'mould': row['mould'],
                       'paired_difference': str(loss(row['old']) - loss(row['new']))})
    return {'line': line, 'cast_count': len(sample), 'observations': sample}


def attainable(n):
    if type(n) is not int or not 0 <= n <= 4096:
        raise YardError("independent observation count out of range")
    return {'units': n, 'best_one_sided_tail': str(Fraction(1, 2 ** n)),
            'can_reach_limit': Fraction(1, 2 ** n) <= LIMIT}


def compare_reports(reference, observed):
    fields(reference, {'yard', 'epoch', 'lines'})
    if not isinstance(reference['lines'], list):
        raise YardError("reference report needs a list of lines")
    if reference['yard'] != observed['yard']:
        raise YardError("reference report comes from another yard")
    prior = {}
    for line in reference['lines']:
        if not isinstance(line, dict) or not {'line', 'eligible', 'tail'} <= line.keys():
            raise YardError("reference decision is missing fields")
        name = ident(line['line'])
        if name in prior or type(line['eligible']) is not bool:
            raise YardError("malformed reference decision")
        probability = loss(line['tail'])
        if probability > 1:
            raise YardError("probability outside the unit interval")
        prior[name] = (probability, line['eligible'])
    changes = []
    for current in observed['lines']:
        name = current['line']
        if name not in prior:
            raise YardError("reference report has different lines")
        tail, eligible = prior.pop(name)
        if current['eligible'] != eligible or Fraction(current['tail']) != tail:
            changes.append({'line': name, 'old_tail': str(tail), 'new_tail': current['tail'],
                            'was_eligible': eligible, 'is_eligible': current['eligible']})
    if prior:
        raise YardError("reference report has different lines")
    return {'from': reference['epoch'], 'to': observed['epoch'], 'changes': changes}


def recorded_directions(state):
    rows = cast_rows(state)
    counts = {line: {'improved': 0, 'degraded': 0, 'same': 0} for line in state['lines']}
    for row in rows:
        left, right = loss(row['old']), loss(row['new'])
        key = 'improved' if left > right else 'degraded' if left < right else 'same'
        counts[row['line']][key] += 1
    return [{'line': line, **value} for line, value in sorted(counts.items())]


def sensitivity(state, reference):
    current = report(state)
    compared = compare_reports(reference, current)
    result = []
    for item in compared['changes']:
        was, now = Fraction(item['old_tail']), Fraction(item['new_tail'])
        result.append({'line': item['line'], 'increase': str(now - was),
                       'crossed_limit': (was <= LIMIT) != (now <= LIMIT)})
    return {'changes': result, 'epoch': current['epoch'], 'limit': str(LIMIT)}


def tail_summary(values):
    usable = [value for value in values if value]
    strict = sum(usable)
    return {'observed': str(strict), 'tail': str(exchange_tail(usable)),
            'units': len(usable), 'effect_direction': (strict > 0) - (strict < 0)}
