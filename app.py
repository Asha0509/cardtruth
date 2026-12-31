"""CardTruth web demo, standard library only. Run: python app.py  ->  http://localhost:8000"""
import json, os, pathlib, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cardtruth as ct

ROOT = pathlib.Path(__file__).parent
MODELS = sorted(ct.MODELS, key=lambda m: not m.startswith('nvidia:'))   # NVIDIA first: no daily cap, so the demo's default never hits one
LIMIT, WINDOW = int(os.environ.get('CARDTRUTH_LIMIT', 20)), 600   # model calls per visitor per 10 minutes
_hits, _lock = {}, threading.Lock()
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")


def allowed(ip):
    """Sliding-window limit so one visitor can't spend the whole API quota."""
    # ponytail: in-memory per process; a shared store if this ever runs on several machines
    now = time.time()
    with _lock:
        q = [t for t in _hits.get(ip, []) if now - t < WINDOW]
        ok = len(q) < LIMIT
        _hits[ip] = q + [now] if ok else q
    return ok


def check(card, text):
    """The checker on the main grader, falling back to the other provider if it is down."""
    try:
        return ct.check_text(card, text)
    except Exception:
        return ct.check_text(card, text, model='openai/gpt-oss-120b')


class H(BaseHTTPRequestHandler):
    def send(self, code, body, kind='application/json'):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', CSP)
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/':
            return self.send(200, (ROOT / 'static/index.html').read_bytes(), 'text/html')
        if self.path == '/healthz':
            return self.send(200, {'ok': True, 'cards': len(json.loads(ct.FACTS.read_text()))})
        if self.path == '/api/cards':
            cards = json.loads(ct.FACTS.read_text())
            return self.send(200, {'models': MODELS, 'cards': sorted(
                ({'id': k, 'name': v['name']} for k, v in cards.items() if v['facts']), key=lambda c: c['name'])})
        if self.path == '/api/scenarios':
            return self.send(200, json.loads(ct.SCENARIOS.read_text()) if ct.SCENARIOS.exists() else {'asked': [], 'mocks': []})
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
            ip = self.client_address[0]
            if os.environ.get('CARDTRUTH_BEHIND_PROXY'):   # only then is X-Forwarded-For set by us, not the visitor
                ip = (self.headers.get('X-Forwarded-For') or ip).split(',')[-1].strip()
            if not allowed(ip):
                return self.send(429, {'error': 'Too many checks from you in 10 minutes. Try again shortly.'})
            card = req.get('card')
            if card not in json.loads(ct.FACTS.read_text()):
                return self.send(400, {'error': 'Pick a card from the list.'})
            if self.path == '/api/check' and not str(req.get('text', '')).strip():
                return self.send(400, {'error': 'Paste the chatbot\'s answer first.'})
            if self.path == '/api/ask' and not str(req.get('question', '')).strip():
                return self.send(400, {'error': 'Type a question first.'})
            if self.path == '/api/ask':
                model = req.get('model') if req.get('model') in MODELS else MODELS[0]
                q = str(req.get('question', ''))[:1000]
                answer = ct.ask(model, q)
                return self.send(200, {'answer': answer, **check(card, answer)})
            if self.path == '/api/check':
                return self.send(200, check(card, str(req.get('text', ''))[:8000]))
            self.send(404, {'error': 'not found'})
        except (RuntimeError, SystemExit) as e:
            self.send(502, {'error': str(e)})
        except json.JSONDecodeError:
            self.send(400, {'error': 'Request was not valid JSON.'})
        except Exception:
            traceback.print_exc()   # details go to the server log, never to the visitor
            self.send(502, {'error': 'The model service did not answer. Try again in a minute.'})

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get('PORT', 8000))
    host = os.environ.get('HOST', '127.0.0.1')   # HOST=0.0.0.0 inside a container
    print(f'CardTruth on http://{host}:{port}')
    ThreadingHTTPServer((host, port), H).serve_forever()
