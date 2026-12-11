"""Local command-line receiver for durable yard operations."""
import argparse
import json
import sys
from pathlib import Path

from ..registry import Book
from ..specimens import YardError
from ..specimens import from_file
from .rehearse import normal_demo
from .routes import DOCUMENT, NUMERIC, OPTIONAL, POST, READ, TEXT
from .service import Yard


def parser_for():
    parser = argparse.ArgumentParser(prog='glyphyard')
    parser.add_argument('--dir', default='yard-state', type=Path)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in sorted(READ | POST):
        sub = commands.add_parser(action)
        sub.add_argument('yard')
        if action in DOCUMENT:
            sub.add_argument('file', type=Path)
        if action in TEXT:
            sub.add_argument('value')
        if action in NUMERIC:
            sub.add_argument('value', type=int)
        if action == 'plan':
            sub.add_argument('--mode', choices=('local', 'fleet'))
        elif action in OPTIONAL:
            sub.add_argument('value', nargs='?')
        if action == 'journal':
            sub.add_argument('--after', type=int, default=0)
            sub.add_argument('--limit', type=int, default=32)
            sub.add_argument('--action-name')
    serve = commands.add_parser('serve')
    serve.add_argument('--host', default='127.0.0.1')
    serve.add_argument('--port', type=int, default=8080)
    demo = commands.add_parser('demo')
    demo.add_argument('yard')
    demo.add_argument('--examples', type=Path, default=Path('examples'))
    return parser


def cli_input(args):
    if args.action in DOCUMENT:
        return from_file(args.file)
    if args.action == 'plan':
        return args.mode
    if args.action == 'journal':
        return {'after': args.after, 'limit': args.limit, 'action': args.action_name}
    return getattr(args, 'value', None)


def main(argv=None):
    args = parser_for().parse_args(argv)
    yard = Yard(Book(args.dir))
    try:
        if args.action == 'serve':
            from .web import serve
            serve(yard, args.host, args.port)
            return 0
        if args.action == 'demo':
            result = normal_demo(yard, args.yard, args.examples)
        else:
            result = yard.act(args.yard, args.action, cli_input(args))
        print(json.dumps(result, sort_keys=True))
    except (OSError, YardError, UnicodeError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0
