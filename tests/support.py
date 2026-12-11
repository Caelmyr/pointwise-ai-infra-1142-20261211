"""Small in-memory fixtures for pure logic and temporary durable workflows."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from glyphyard.counter.service import Yard
from glyphyard.registry.book import Book, blank
from glyphyard.specimens.casts import batch
from glyphyard.specimens.pages import from_file


EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def fixture(name):
    return from_file(EXAMPLES / (name + '.json'))


def ready(sample='mixed'):
    state = blank('mill')
    state['lines'] = ['A', 'B']
    state['pages'] = {'shift-start': batch(fixture(sample + '-casts'), state['lines'])}
    state['frozen'] = True
    return state


def cast(name='p', line='A', root='r', old='1', new='0'):
    return {'cast': name, 'line': line, 'mould': root, 'old': old, 'new': new}


def set_casts(rows):
    state = ready()
    state['pages'] = {'sheet': batch({'page': 'sheet', 'casts': deepcopy(rows)}, state['lines'])}
    return state


class YardCase(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.yard = Yard(Book(self.path))

    def act(self, action, request=None, yard='mill'):
        return self.yard.act(yard, action, request)

    def load(self, sample='mixed'):
        self.act('open', fixture('lines'))
        self.act('feed', fixture(sample + '-casts'))
        return self.act('freeze')

    def activate(self, mode=None):
        return self.act('activate', self.act('plan', mode))

    def ticket(self, name):
        return self.act('label', fixture('label-' + name))
