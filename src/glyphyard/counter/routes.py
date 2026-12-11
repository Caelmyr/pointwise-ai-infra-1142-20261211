"""Shared route descriptions for the workshop CLI and JSON service."""
from urllib.parse import parse_qs, unquote, urlsplit

from ..specimens import YardError


DOCUMENT = {'open', 'feed', 'activate', 'merge', 'label', 'pallet', 'decode', 'merge-preview',
            'witness', 'case', 'group-fit', 'plan-check', 'pallet-check', 'positions',
            'verify-code', 'shelf', 'stat-diff', 'stat-sensitivity', 'signed-positions',
            'plan-switches', 'pallet-manifest'}
TEXT = {'receipt', 'read-label', 'group', 'declaration', 'cast', 'route', 'read-line', 'issue-event',
        'partition', 'mould-history'}
OPTIONAL = {'plan', 'observe', 'decision', 'pages', 'link-log'}
NUMERIC = {'resolution', 'since'}
READ = {'status', 'stat', 'moulds', 'audit', 'snapshot', 'freeze-check', 'line-overlap', 'groups',
        'installed', 'route-delta', 'order-counts', 'formats', 'inventory', 'candidate', 'route-key',
        'directions', 'issued', 'journal'} | TEXT | OPTIONAL | NUMERIC
POST = DOCUMENT | {'freeze'}


class RouteError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def route(method, raw):
    parts = urlsplit(raw)
    segments = parts.path.split('/')
    if len(segments) != 4 or segments[1] != 'yards' or not segments[2]:
        raise RouteError(404, "no such route")
    action = segments[3]
    if action not in READ | POST:
        raise RouteError(404, "unknown action")
    if action not in (READ if method == 'GET' else POST):
        raise RouteError(405, "method does not match action")
    fields = parse_qs(parts.query, keep_blank_values=True, strict_parsing=True, max_num_fields=6)
    if any(len(values) != 1 or not values[0] for values in fields.values()):
        raise YardError("provide each query field once")
    return unquote(segments[2]), action, {k: vals[0] for k, vals in fields.items()}


def options(action, query):
    if action == 'journal':
        if not set(query) <= {'after', 'limit', 'action'}:
            raise YardError("unexpected journal options")
        return {key: int(value) if key in ('after', 'limit') else value for key, value in query.items()}
    if action in TEXT | OPTIONAL | NUMERIC:
        key = 'mode' if action == 'plan' else 'value'
        if set(query) - {key}:
            raise YardError("unexpected query option")
        if action in (TEXT | NUMERIC) and key not in query:
            raise YardError(f"missing {key}")
        selected = query.get(key)
        return int(selected) if action in NUMERIC else selected
    if query:
        raise YardError("action does not take query options")
    return None
