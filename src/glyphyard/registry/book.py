"""Yard snapshots stored as one durable document under a separate lock."""
import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from .snapshot import check_yard


def blank(yard):
    return {'yard': yard, 'lines': [], 'pages': {}, 'frozen': False,
            'links': [], 'plan': None, 'labels': {}, 'events': []}


def committed(path, data):
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            json.dump(data, stream, sort_keys=True, ensure_ascii=True)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(pending, path)
            handle = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(handle)
            finally:
                os.close(handle)
        finally:
            pending.unlink(missing_ok=True)


class Book:
    def __init__(self, directory):
        self.directory = Path(directory)

    @contextmanager
    def open(self, yard, write=False):
        self.directory.mkdir(parents=True, exist_ok=True)
        state_path = self.directory / (yard + '.json')
        lock_path = self.directory / (yard + '.lock')
        with lock_path.open('ab') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            if state_path.is_file():
                data = check_yard(yard, json.loads(state_path.read_text(encoding='utf-8')))
            else:
                data = blank(yard)
            before = len(data['events'])
            yield data
            if write and len(data['events']) != before:
                committed(state_path, data)
