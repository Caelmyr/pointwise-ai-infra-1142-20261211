"""Single-ticket readout and operator checks of pallet contents."""
from ..specimens import YardError, fields, ident
from .slips import read_mark, read_pallet


def retained(state, key):
    key = ident(key)
    try:
        return state['labels'][key]
    except KeyError as exc:
        raise YardError("label order is not signed") from exc


def decode_order(state, key):
    label = retained(state, key)
    return {'order': label['order'], 'edition': label['edition'],
            'code': read_mark(label['wire'], label['edition']), 'issued_epoch': label['epoch']}


def same_request(old, fresh):
    if any(old[key] != fresh[key] for key in ('order', 'line', 'code')):
        raise YardError("label order conflicts with signed order")
    return old


def inspect_pallet(state, doc):
    decoded = read_pallet(doc)
    records = []
    for item, wire in zip(decoded, doc['wires']):
        signed = retained(state, item['order'])
        if wire != signed['wire'] or signed['edition'] != doc['edition']:
            raise YardError("pallet wire does not match signed label")
        records.append({**item, 'line': signed['line'], 'issue_epoch': signed['epoch']})
    return {'edition': doc['edition'], 'count': len(records), 'records': records}


def shelf(state, options=None):
    if options is None:
        options = {'line': None, 'edition': None}
    fields(options, {'line', 'edition'})
    line, edition = options['line'], options['edition']
    if line is not None and ident(line) not in state['lines']:
        raise YardError("line is not registered")
    if edition not in (None, 'old', 'new'):
        raise YardError("unknown label edition")
    slips = sorted(state['labels'].values(), key=lambda row: (row['epoch'], row['order']))
    scoped = [slip for slip in slips if line in (None, slip['line'])
              and edition in (None, slip['edition'])]
    return {'yard': state['yard'], 'count': len(scoped), 'labels': scoped}


def verify_code(state, request):
    fields(request, {'order', 'code'})
    given = ident(request['code'])
    decoded = decode_order(state, request['order'])
    return {**decoded, 'matches': decoded['code'] == given}


def order_counts(state):
    by_line = {}
    for row in state['labels'].values():
        counts = by_line.setdefault(row['line'], {'old': 0, 'new': 0, 'total': 0})
        counts[row['edition']] += 1
        counts['total'] += 1
    return [{'line': name, **by_line[name]} for name in sorted(by_line)]


def pallet_manifest(doc):
    import hashlib
    import json

    rows = read_pallet(doc)
    encoded = json.dumps(doc, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    return {'count': len(rows), 'edition': doc['edition'], 'orders': [item['order'] for item in rows],
            'digest': hashlib.sha256(encoded.encode('ascii')).hexdigest()}


def read_back_line(state, line):
    checked = ident(line)
    if checked not in state['lines']:
        raise YardError("line is not registered")
    records = shelf(state, {'line': checked, 'edition': None})['labels']
    return {'line': checked, 'labels': [decode_order(state, row['order']) for row in records]}


def signed_positions(state, query):
    fields(query, {'orders', 'edition'})
    if not isinstance(query['orders'], list) or query['edition'] not in ('old', 'new'):
        raise YardError("positions need orders and a known dictionary")
    wanted = query['edition']
    result = []
    for number, key in enumerate(query['orders']):
        found = retained(state, key)
        result.append({'order': found['order'], 'position': number,
                       'readable': found['edition'] == wanted, 'wire': found['wire']})
    return {'dictionary': wanted, 'positions': result}
