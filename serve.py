"""Local question page: py -3 serve.py --repo PATH [--commit REF] [--port 8780]."""

import argparse
import json
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pm_code_answers import utf8_output
from pm_code_answers.ask import ask, list_answers
from pm_code_answers.snapshot import resolve_sha

PAGE = Path(__file__).parent / "web" / "index.html"
LOCK = threading.Lock()  # one question at a time keeps the machine responsive


def make_handler(repo: Path, ref: str):
    class Handler(BaseHTTPRequestHandler):
        def send(self, code: int, body: bytes, kind: str = "application/json"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, code: int, obj):
            self.send(code, json.dumps(obj).encode())

        def from_this_page(self) -> bool:
            """False for a request another website made, directly or under a name it points here."""
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            return (host.rsplit(":", 1)[0].lower() in ("127.0.0.1", "localhost")
                    and origin in (None, f"http://{host}"))

        def do_GET(self):
            if not self.from_this_page():
                return self.send_json(403, {"error": "Open this page at 127.0.0.1 or localhost"})
            if self.path in ("/", "/index.html"):
                return self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if self.path == "/api/answers":
                sha = resolve_sha(repo, ref)
                return self.send_json(200, {
                    "repo": repo.name, "sha": sha,
                    "answers": list_answers(repo, sha),
                })
            self.send_json(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/ask":
                return self.send_json(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length)
                if not self.from_this_page() or self.headers.get_content_type() != "application/json":
                    return self.send_json(403, {"error": "Questions are taken as JSON from this page only"})
                question = str(json.loads(body or b"{}").get("question", "")).strip()
            except (ValueError, json.JSONDecodeError):
                return self.send_json(400, {"error": "bad request"})
            if not question:
                return self.send_json(400, {"error": "Ask a question first"})
            if not LOCK.acquire(blocking=False):
                return self.send_json(429, {"error": "Another question is running, try again in a minute"})
            try:
                rec = ask(repo, question, ref)
            except Exception as e:  # surface the reason on the page
                return self.send_json(500, {"error": str(e)})
            finally:
                LOCK.release()
            rec["stale"] = False
            self.send_json(200, rec)

        def log_message(self, fmt, *args):
            pass

    return Handler


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # a second server on a busy port must fail, not share it

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows lets two servers share a port without it
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:  # there a busy port still fails, and a restart does not wait for old connections to clear
            self.allow_reuse_address = True
        super().server_bind()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True)
    p.add_argument("--commit", default="HEAD", help="branch, tag or commit to answer from")
    p.add_argument("--port", type=int, default=8780)
    a = p.parse_args()
    utf8_output()
    repo = Path(a.repo).resolve()
    try:
        sha = resolve_sha(repo, a.commit)
    except RuntimeError as e:
        sys.exit(f"error: {e}")
    try:
        server = Server(("127.0.0.1", a.port), make_handler(repo, a.commit))
    except OSError:
        sys.exit(f"error: port {a.port} is in use; pick another with --port")
    print(f"Answering from {repo.name} at {sha[:7]}: http://127.0.0.1:{a.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
