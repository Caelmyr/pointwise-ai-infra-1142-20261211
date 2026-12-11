"""Cross-check snapshot identities at the shift desk."""
from ..specimens import YardError, ident


def describe(state):
    counts = {line: {'old': 0, 'new': 0} for line in state['lines']}
    for item in state['labels'].values():
        counts[item['line']][item['edition']] += 1
    current = state['plan']
    return {'yard': state['yard'], 'lines': state['lines'], 'frozen': state['frozen'],
            'active_epoch': current['epoch'] if current else None, 'mould_epoch': len(state['links']),
            'latest_event': len(state['events']), 'label_counts': counts, 'pages': len(state['pages'])}


def check_yard(expected, snapshot):
    if not isinstance(snapshot, dict) or snapshot.get('yard') != expected:
        raise YardError("yard snapshot identity mismatch")
    keep = {'yard', 'lines', 'pages', 'frozen', 'links', 'plan', 'labels', 'events'}
    if set(snapshot) != keep:
        raise YardError("yard snapshot has invalid structure")
    return snapshot


def active_link_events(state, record=None):
    if record is not None:
        ident(record)
    return [item for item in state['events'] if item['action'] == 'merge'
            and record in (None, item['subject'])]


def freeze_check(state):
    from ..specimens import observe

    recorded = [evt for evt in state['events'] if evt['action'] == 'freeze']
    summary = observe(state)
    fingerprints = [evt['subject']['fingerprint'] for evt in recorded
                    if isinstance(evt['subject'], dict)]
    if len(recorded) > 1:
        raise YardError("yard has more than one freeze event")
    return {'frozen': state['frozen'], 'current': summary['fingerprint'],
            'registered': fingerprints[0] if fingerprints else None,
            'matches': fingerprints == [summary['fingerprint']]}


def running_issuance(state):
    current = {'old': 0, 'new': 0}
    by_epoch = {i: dict(current) for i in range(len(state['links']) + 1)}
    for row in state['labels'].values():
        if row['epoch'] not in by_epoch:
            raise YardError("label refers to unknown mould epoch")
        by_epoch[row['epoch']][row['edition']] += 1
    for counts in by_epoch.values():
        for edition, n in counts.items():
            current[edition] += n
    return {'yard': state['yard'], 'aggregate': current, 'epochs': by_epoch}
