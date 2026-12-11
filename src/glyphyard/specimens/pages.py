"""Transport and original observations, independent of the statistics report."""
import json
from fractions import Fraction
from hashlib import sha256

from .casts import YardError, cast_rows, ident, loss


MAX_BYTES = 524288


def checked_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise YardError(f"duplicate input field: {key}")
        result[key] = value
    return result


def parse(blob):
    if len(blob) > MAX_BYTES:
        raise YardError("input document too large")
    try:
        return json.loads(blob.decode('utf-8'), object_pairs_hook=checked_object)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise YardError("invalid UTF-8 JSON document") from exc


def from_file(filename):
    with filename.open('rb') as stream:
        return parse(stream.read(MAX_BYTES + 1))


def fingerprint(rows):
    canonical = json.dumps(rows, ensure_ascii=True, sort_keys=True, separators=(',', ':'))
    return sha256(canonical.encode('ascii')).hexdigest()


def observe(state, selection=None):
    if selection is not None and ident(selection) not in state['lines']:
        raise YardError("line is not registered")
    lines = [selection] if selection else state['lines']
    rows = cast_rows(state)
    included = []
    for line in lines:
        observed = [item for item in rows if item['line'] == line]
        moulds = sorted({item['mould'] for item in observed})
        totals = {edition: str(sum((loss(item[edition]) for item in observed), Fraction(0)))
                  for edition in ('old', 'new')}
        included.append({'line': line, 'casts': len(observed), 'mould_names': moulds,
                         'loss_totals': totals})
    return {'yard': state['yard'], 'lines': included, 'pages': len(state['pages']),
            'fingerprint': fingerprint(rows), 'frozen': state['frozen']}


def page_manifest(state, page=None):
    rows = cast_rows(state)
    seen = {}
    for name, entry in sorted(state['pages'].items()):
        for item in entry['casts']:
            seen.setdefault(item['cast'], []).append(name)
    if page is not None and ident(page) not in state['pages']:
        raise YardError("unknown scan page")
    result = []
    for name, entry in sorted(state['pages'].items()):
        if page not in (None, name):
            continue
        duplicate = sum(len(seen[item['cast']]) > 1 for item in entry['casts'])
        result.append({'page': name, 'casts': len(entry['casts']), 'shared_casts': duplicate,
                       'lines': sorted({item['line'] for item in entry['casts']})})
    return {'pages': result, 'unique_casts': len(rows), 'repeated_casts': sorted(
        key for key, copies in seen.items() if len(copies) > 1)}


def line_inventory(state):
    rows = cast_rows(state)
    grouped = {line: {'moulds': set(), 'casts': 0, 'complete_pairs': 0} for line in state['lines']}
    for row in rows:
        view = grouped[row['line']]
        view['moulds'].add(row['mould'])
        view['casts'] += 1
        view['complete_pairs'] += bool(row['old'] is not None and row['new'] is not None)
    return [{'line': line, 'named_moulds': len(view['moulds']), 'casts': view['casts'],
             'complete_pairs': view['complete_pairs']} for line, view in grouped.items()]
