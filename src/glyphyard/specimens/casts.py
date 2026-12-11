"""Input records for paired error observations on real casts."""
from fractions import Fraction


class YardError(ValueError):
    """A malformed request or an action the casting yard cannot fulfill."""


def ident(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 48:
        raise YardError("invalid identifier")
    if not all(ch.isascii() and (ch.isalnum() or ch in '-_.') for ch in value):
        raise YardError("invalid identifier")
    return value


def fields(obj, names):
    if not isinstance(obj, dict) or set(obj) != set(names):
        raise YardError(f"expected fields: {', '.join(sorted(names))}")
    return obj


def loss(value):
    if type(value) not in (int, str):
        raise YardError("loss must be an integer or exact rational")
    try:
        checked = Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise YardError("invalid loss fraction") from exc
    if checked < 0:
        raise YardError("loss cannot be negative")
    return checked


def batch(raw, lines):
    fields(raw, {'page', 'casts'})
    page = ident(raw['page'])
    if not isinstance(raw['casts'], list) or not raw['casts']:
        raise YardError("page has no casts")
    seen = {}
    for row in raw['casts']:
        fields(row, {'cast', 'line', 'mould', 'old', 'new'})
        key = ident(row['cast'])
        line = ident(row['line'])
        if line not in lines:
            raise YardError("cast line is not registered")
        value = {**row, 'line': line, 'mould': ident(row['mould']),
                 'old': str(loss(row['old'])), 'new': str(loss(row['new']))}
        if key in seen and seen[key] != value:
            raise YardError("conflicting cast in page")
        seen[key] = value
    return {'page': page, 'casts': [seen[key] for key in sorted(seen)]}


def cast_rows(state):
    unique = {}
    for page in state['pages'].values():
        for item in page['casts']:
            unique[item['cast']] = item
    return [unique[key] for key in sorted(unique)]


def limits(lines):
    if not isinstance(lines, list) or not lines:
        raise YardError("provide different registered lines")
    checked = [ident(line) for line in lines]
    if len(set(checked)) != len(checked):
        raise YardError("provide different registered lines")
    return sorted(checked)


def split_record(state, key):
    name = ident(key)
    versions = []
    for page, data in sorted(state['pages'].items()):
        for item in data['casts']:
            if item['cast'] == name:
                versions.append((page, item))
    if not versions:
        raise YardError("cast was not received")
    return {'cast': name, 'paired': versions[0][1], 'pages': [page for page, _ in versions]}


def immutable_page(state, document):
    new = batch(document, state['lines'])
    page = new['page']
    old = state['pages'].get(page)
    if old is not None and old != new:
        raise YardError("conflicting page")
    indexed = {item['cast']: item for item in cast_rows(state)}
    for item in new['casts']:
        known = indexed.get(item['cast'])
        if known is not None and known != item:
            raise YardError("conflicting cast across pages")
    return new, old is None
