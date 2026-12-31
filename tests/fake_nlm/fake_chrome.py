"""A stand-in for Google Chrome: answers /json/version on --remote-debugging-port until it is closed."""
import http.server, json, os, sys


def main():
    opt = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    with open(os.path.join(opt["user-data-dir"], "started.json"), "w") as fh: json.dump(sys.argv[1:], fh)

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b'{"Browser": "Fake/1"}')
        def log_message(self, *a): pass
    http.server.HTTPServer(("127.0.0.1", int(opt["remote-debugging-port"])), Page).serve_forever()
