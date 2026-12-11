"""JSON HTTP interface for the casting-yard counter."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..specimens import YardError
from ..specimens import MAX_BYTES, parse
from .routes import RouteError, options, route


class CounterHandler(BaseHTTPRequestHandler):
    server_version = 'Glyphyard/1'

    def answer(self, status, data):
        body = json.dumps(data, sort_keys=True).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def request_document(self):
        length = self.headers.get('Content-Length', '0')
        if not length.isdecimal() or len(length) > 8:
            raise YardError("invalid Content-Length")
        amount = int(length)
        if amount > MAX_BYTES:
            raise RouteError(413, "input document too large")
        if not amount:
            return None
        if self.headers.get_content_type() != 'application/json':
            raise RouteError(415, "expected application/json")
        data = self.rfile.read(amount)
        if len(data) != amount:
            raise YardError("truncated request document")
        return parse(data)

    def serve_action(self, method):
        try:
            if method == 'GET' and self.path == '/healthz':
                self.answer(200, {'service': 'glyphyard', 'ok': True})
                return
            yard, action, query = route(method, self.path)
            if method == 'POST':
                if query:
                    raise YardError("send POST options as JSON")
                argument = self.request_document()
            else:
                argument = options(action, query)
            result = self.server.yard.act(yard, action, argument)
        except RouteError as exc:
            self.answer(exc.status, {'error': str(exc)})
        except ValueError as exc:
            self.answer(400, {'error': str(exc)})
        except OSError:
            self.answer(503, {'error': 'yard store unavailable'})
        else:
            self.answer(200, result)

    def do_GET(self):
        self.serve_action('GET')

    def do_POST(self):
        self.serve_action('POST')

    def log_message(self, format, *args):
        pass


def server_for(yard, host, port):
    server = ThreadingHTTPServer((host, port), CounterHandler)
    server.yard = yard
    return server


def serve(yard, host, port):
    with server_for(yard, host, port) as http:
        try:
            http.serve_forever(poll_interval=0.1)
        except KeyboardInterrupt:
            pass
