"""Normal single-mark and pallet files consumed by dictionary readers."""
from ..specimens import YardError, fields, ident


def encode(code, edition):
    if edition == 'new':
        return 'N.' + code[::-1]
    return 'O.' + code


def read_mark(wire, edition):
    prefix, sep, value = wire.partition('.')
    if not sep or prefix != {'old': 'O', 'new': 'N'}[edition]:
        raise YardError("pallet reader cannot decode mixed dictionaries")
    ident(value)
    return value[::-1] if edition == 'new' else value


def single(state, request, edition):
    fields(request, {'order', 'line', 'code'})
    line = ident(request['line'])
    if line not in state['lines']:
        raise YardError("label line is not registered")
    order, code = ident(request['order']), ident(request['code'])
    return {'order': order, 'line': line, 'code': code, 'edition': edition,
            'wire': encode(code, edition), 'epoch': len(state['links'])}


def pallet(state, orders):
    if not isinstance(orders, list) or len(orders) < 2:
        raise YardError("pallet needs two or more signed orders")
    orders = [ident(order) for order in orders]
    if len(set(orders)) != len(orders) or any(order not in state['labels'] for order in orders):
        raise YardError("pallet needs different signed orders from this yard")
    rows = [state['labels'][order] for order in orders]
    editions = {row['edition'] for row in rows}
    if len(editions) > 1:
        blockers = sorted((order, row['edition']) for order, row in zip(orders, rows))
        raise YardError(
            "signed labels do not share one dictionary; pallet cannot be combined: "
            + ", ".join(f"{order} uses {edition}" for order, edition in blockers))
    return {'edition': rows[0]['edition'], 'orders': orders, 'wires': [row['wire'] for row in rows]}


def read_pallet(doc):
    fields(doc, {'edition', 'orders', 'wires'})
    if doc['edition'] not in ('old', 'new') or not isinstance(doc['orders'], list):
        raise YardError("invalid pallet edition or orders")
    orders = [ident(value) for value in doc['orders']]
    if len(orders) < 2 or len(set(orders)) != len(orders):
        raise YardError("pallet orders must be distinct and complete")
    if not isinstance(doc['wires'], list) or len(orders) != len(doc['wires']):
        raise YardError("orders and pallet marks do not correspond")
    result = []
    for order, wire in zip(orders, doc['wires']):
        if not isinstance(wire, str):
            raise YardError("pallet wire needs text")
        result.append({'order': order, 'code': read_mark(wire, doc['edition'])})
    return result


def geometric_order(state, orders):
    """Show signed positions for the loading crew before pallet export."""
    if not isinstance(orders, list) or len(orders) < 2:
        raise YardError("pallet needs two or more signed orders")
    names = [ident(order) for order in orders]
    if len(set(names)) != len(names) or any(order not in state['labels'] for order in names):
        raise YardError("pallet needs different signed orders from this yard")
    found = []
    for order in names:
        slip = state['labels'][order]
        found.append({'order': order, 'line': slip['line'], 'edition': slip['edition'],
                      'position': len(found), 'epoch': slip['epoch']})
    edition_set = {entry['edition'] for entry in found}
    return {'positions': found, 'dictionary_available': len(edition_set) == 1,
            'blocked': sorted(entry['order'] for entry in found) if len(edition_set) > 1 else []}


def formats():
    return [{'edition': 'old', 'prefix': 'O', 'current': False},
            {'edition': 'new', 'prefix': 'N', 'current': True}]
