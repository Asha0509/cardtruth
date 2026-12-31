"""CardTruth web demo, standard library only. Run: python app.py  ->  http://localhost:8000"""
import json, pathlib, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cardtruth as ct

ROOT = pathlib.Path(__file__).parent
MODELS = ['llama-3.3-70b-versatile', 'llama-3.1-8b-instant', 'openai/gpt-oss-20b']


class H(BaseHTTPRequestHandler):
    def send(self, code, body, kind='application/json'):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/':
            return self.send(200, (ROOT / 'static/index.html').read_bytes(), 'text/html')
        if self.path == '/api/cards':
            cards = json.loads(ct.FACTS.read_text())
            return self.send(200, {'models': MODELS, 'cards': sorted(
                ({'id': k, 'name': v['name']} for k, v in cards.items() if v['facts']), key=lambda c: c['name'])})
        if self.path == '/api/results':
            f = ROOT / 'results/summary.json'
            return self.send(200, json.loads(f.read_text()) if f.exists() else {})
        self.send(404, {'error': 'not found'})

    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if n > 20000:
                return self.send(413, {'error': 'Text too long (max 20,000 bytes).'})
            req = json.loads(self.rfile.read(n) or b'{}')
            card = req.get('card')
            if card not in json.loads(ct.FACTS.read_text()):
                return self.send(400, {'error': 'Pick a card from the list.'})
            if self.path == '/api/ask':
                model = req.get('model') if req.get('model') in MODELS else MODELS[0]
                q = str(req.get('question', ''))[:1000]
                answer = ct.ask(model, q)
                return self.send(200, {'answer': answer, **ct.check_text(card, answer)})
            if self.path == '/api/check':
                return self.send(200, ct.check_text(card, str(req.get('text', ''))[:8000]))
            self.send(404, {'error': 'not found'})
        except (RuntimeError, SystemExit) as e:
            self.send(502, {'error': str(e)})

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f'CardTruth on http://localhost:{port}')
    ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
