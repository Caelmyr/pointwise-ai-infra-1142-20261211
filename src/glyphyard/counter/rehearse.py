"""A normal shift with labels legible on one dictionary."""
from ..specimens import from_file


def normal_demo(yard, name, fixtures):
    yard.act(name, 'open', from_file(fixtures / 'lines.json'))
    yard.act(name, 'feed', from_file(fixtures / 'independent-casts.json'))
    yard.act(name, 'freeze')
    plan = yard.act(name, 'plan')
    yard.act(name, 'activate', plan)
    receipts = []
    for letter in ('a', 'b'):
        receipts.append(yard.act(name, 'label', from_file(fixtures / f'label-{letter}.json')))
    artifact = yard.act(name, 'pallet', from_file(fixtures / 'pallet.json'))
    decoded = yard.act(name, 'decode', artifact)
    return {'yard': name, 'plan': plan, 'receipts': receipts, 'pallet': artifact,
            'decoded': decoded, 'snapshot': yard.act(name, 'snapshot')}
