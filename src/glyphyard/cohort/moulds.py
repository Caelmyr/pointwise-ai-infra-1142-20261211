"""Known dependence links between manufacturing mould identifiers."""
from ..specimens import YardError, fields, ident


def roots(names, links):
    groups = {name: name for name in names}

    def root(name):
        while groups[name] != name:
            name = groups[name]
        return name

    for link in links:
        first, second = sorted((root(link['left']), root(link['right'])))
        if first != second:
            groups[second] = first
    return {name: root(name) for name in sorted(groups)}


def register(data, names, links):
    fields(data, {'left', 'right', 'record'})
    record = ident(data['record'])
    left, right = sorted((ident(data['left']), ident(data['right'])))
    if left == right or left not in names or right not in names:
        raise YardError("merge must reference two known moulds")
    new = {'record': record, 'left': left, 'right': right}
    for link in links:
        if link['record'] == record:
            if link != new:
                raise YardError("mould declaration conflicts with existing record")
            return new, False
    groups = roots(names, links)
    if groups[left] == groups[right]:
        raise YardError("moulds already have the same known root")
    return new, True


def groups(state):
    from ..specimens import cast_rows

    rows = cast_rows(state)
    names = {item['mould'] for item in rows}
    representative = roots(names, state['links'])
    result = {}
    for name, root_name in representative.items():
        parent = result.setdefault(root_name, {'root': root_name, 'members': [], 'line_counts': {}})
        parent['members'].append(name)
    for row in rows:
        line = row['line']
        counts = result[representative[row['mould']]]['line_counts']
        counts[line] = counts.get(line, 0) + 1
    return [result[name] for name in sorted(result)]


def tagged_members(state, name):
    sought = ident(name)
    for group in groups(state):
        if sought in group['members']:
            return group
    raise YardError("mould is not registered")
