"""STUB of Ollama's /api/embed for sandbox E2E tests (hash-based vectors, NOT a real model)."""
import hashlib, json, re, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

DIM = 768

def embed(text):
    v = [0.0] * DIM
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % DIM] += 1.0
    n = sum(x * x for x in v) ** 0.5 or 1.0
    return [x / n for x in v]

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        self._send(200, {"models": []})  # deliberately empty so the real-Ollama pytest stays skipped
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/embed":
            inputs = data["input"] if isinstance(data["input"], list) else [data["input"]]
            self._send(200, {"embeddings": [embed(t) for t in inputs]})
        else:
            self._send(404, {})

if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 11434), H).serve_forever()
