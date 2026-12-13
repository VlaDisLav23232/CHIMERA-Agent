"""Expose the Modal Ollama server (webapp/modal_ollama.py) at http://localhost:11434, where the agent expects Ollama.

Requests are passed through unchanged, with the Modal proxy-auth token added. Everything the agent sends to the model
leaves this machine, so the demo's live runs take only cases typed into the form, never the challenge data.

    MODAL_OLLAMA_URL=https://<workspace>--chimera-ollama-ollama.<region>.modal.run MODAL_KEY=wk-... MODAL_SECRET=ws-... \
        .venv/bin/python -m webapp.forward
"""
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 11434
# The agent waits up to its request_timeout (600 s) for one model call; a cold start adds a minute or two on top.
TIMEOUT = 900
HOP_BY_HOP = {"connection", "keep-alive", "transfer-encoding", "content-length", "content-encoding", "host"}


def make_handler(upstream: str, key: str, secret: str):
    class Forward(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def relay(self):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None
            headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_BY_HOP}
            request = urllib.request.Request(upstream + self.path, data=body, method=self.command,
                                             headers={**headers, "Modal-Key": key, "Modal-Secret": secret})
            try:
                with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                    self.reply(response.status, response.headers, response.read())
            except urllib.error.HTTPError as error:
                self.reply(error.code, error.headers, error.read())

        def reply(self, status, headers, payload: bytes):
            self.send_response(status)
            for k, v in headers.items():
                if k.lower() not in HOP_BY_HOP:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_HEAD = do_DELETE = relay

    return Forward


def main() -> None:
    upstream = os.environ["MODAL_OLLAMA_URL"].rstrip("/")
    if not upstream.startswith("https://"):
        raise SystemExit("MODAL_OLLAMA_URL must be the https:// URL of the deployed Modal app")
    server = ThreadingHTTPServer(("127.0.0.1", PORT), make_handler(upstream, os.environ["MODAL_KEY"],
                                                                    os.environ["MODAL_SECRET"]))
    print(f"Forwarding http://127.0.0.1:{PORT} -> {upstream}")
    server.serve_forever()


if __name__ == "__main__":
    main()
