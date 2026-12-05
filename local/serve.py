"""Serve the application and run image generation locally, one request at a time."""
from argparse import ArgumentParser
import base64
import binascii
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from engine import Engine
from plans import CATALOG, pick_styles
from quota import DailyQuota
from feedback import Feedback

MAX_BODY = 10_000_000
ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = json.loads((ROOT / "docs" / "questions.json").read_text(encoding="utf-8"))


class Handler(SimpleHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(30)
        super().setup()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def allowed_host(self):
        host = self.headers.get("Host")
        return host in self.server.allowed_hosts

    def log_request(self, code="-", size="-"):
        # Feedback operations leave no per-request access record in this app.
        if not self.server.public_origin and self.path not in {"/api/feedback", "/api/feedback-summary"}:
            super().log_request(code, size)

    def json_reply(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed_host():
            self.send_error(403)
        elif self.path == "/api/status":
            self.json_reply({"ready": True, "feedback": self.server.feedback is not None, "cloud": bool(self.server.public_origin)})
        elif self.path == "/api/feedback-summary" and self.server.feedback is not None:
            self.json_reply(self.server.feedback.summary())
        else:
            super().do_GET()

    def do_POST(self):
        if not self.allowed_host():
            return self.send_error(403)
        origin = self.headers.get("Origin")
        expected_origin = self.server.public_origin or "http://" + self.headers["Host"]
        if (self.server.public_origin or origin) and origin != expected_origin:
            return self.send_error(403)
        if self.path not in {"/api/generate", "/api/feedback"}:
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_error(400)
        if not 0 < length <= MAX_BODY:
            return self.send_error(413)
        if self.path == "/api/feedback":
            if self.server.feedback is None:
                return self.send_error(404)
            if length > 1024:
                return self.send_error(413)
            try:
                self.server.feedback.record(json.loads(self.rfile.read(length)))
            except (ValueError, UnicodeDecodeError):
                return self.json_reply({"saved": False}, 400)
            return self.json_reply({"saved": True})
        if not self.server.generation_lock.acquire(blocking=False):
            return self.send_error(429)
        try:
            self.generate(length)
        finally:
            self.server.generation_lock.release()

    def generate(self, length):
        def emit(item):
            self.wfile.write((json.dumps(item, ensure_ascii=False) + "\n").encode())
            self.wfile.flush()

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.end_headers()
        try:
            try:
                request = json.loads(self.rfile.read(length))
                concern = request["concern"].strip()
                answers = request["answers"]
                if len(concern) > 500 or any(
                    answers.get(question["id"], "unknown" if question.get("control") == "select" else None) not in question["options"] for question in QUESTIONS
                ):
                    raise ValueError
                data = base64.b64decode(request["photo"], validate=True)
                reference = base64.b64decode(request["reference"], validate=True)
                detail = request.get("concernPhoto")
                concern_photo = base64.b64decode(detail, validate=True) if detail else None
            except (ValueError, AttributeError, TypeError, KeyError, binascii.Error):
                return emit({"type": "error", "message": "顔写真と髪型写真を選び、すべての質問に回答してください。"})
            if self.server.quota and not self.server.quota.reserve():
                return emit({"type": "error", "message": "本日の無料生成枠に達しました。日本時間の翌日以降にお試しください。"})
            prepared = self.server.engine.prepare(data)
            reference_length, hair_color = self.server.engine.reference_features(reference)
            if concern_photo:
                try:
                    _, detail_color = self.server.engine.reference_features(concern_photo)
                    hair_color = detail_color
                except ValueError:
                    pass  # A close-up may lack a detectable hair region.
            styles, matched, texture, cases = pick_styles(concern, answers, reference_length)
            emit({"type": "started", "matched": matched})
            generated_images = set()
            for index, style in enumerate(styles, 1):
                started = monotonic()
                photo = self.server.engine.generate(prepared, style, seed=1200 + index, hair_color=hair_color, texture_hint=texture)
                if photo in generated_images:
                    raise ValueError("同じ画像が生成されました。別の写真でお試しください。")
                generated_images.add(photo)
                case = cases.get(style.name, {})
                sources = list(dict.fromkeys([*case.get("sources", ()), *style.sources]))
                emit({"type": "result", "name": style.name, "reason": style.reason,
                      "advice": case.get("advice"), "sources": sources, "photo": photo})
                print(f"Generated candidate {index} in {monotonic() - started:.1f}s", flush=True)
            emit({"type": "done"})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except ValueError as exc:
            emit({"type": "error", "message": str(exc)})
        except Exception as exc:
            print(f"Generation failed: {type(exc).__name__}", flush=True)
            emit({"type": "error", "message": "画像生成に失敗しました。処理環境を確認してください。"})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--segmenter", required=True, type=Path)
    parser.add_argument("--host", default="127.0.0.1", type=ipaddress.IPv4Address)
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--bf16", action="store_true")
    parser.add_argument("--feedback-db", type=Path, help="Opt in to the local aggregate feedback pilot")
    parser.add_argument("--public-origin", help="Exact HTTPS origin served by a reverse proxy on this machine")
    parser.add_argument("--daily-limit", type=int, default=10, help="Generation requests allowed per Japan-time day in cloud mode")
    args = parser.parse_args()
    if args.daily_limit < 1:
        parser.error("--daily-limit must be a positive integer")
    public_host = None
    if args.public_origin:
        parsed = urlsplit(args.public_origin)
        if (not args.host.is_loopback or args.feedback_db or parsed.scheme != "https"
                or not parsed.hostname or parsed.netloc != parsed.hostname
                or args.public_origin != f"https://{parsed.hostname}"):
            parser.error("cloud mode requires a loopback listener, feedback disabled and https://hostname")
        public_host = parsed.hostname
    if args.host not in ipaddress.IPv4Network("127.0.0.0/8") and not any(
        args.host in ipaddress.IPv4Network(network) for network in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")
    ):
        parser.error("--host must be loopback or the PC's private IPv4 address")
    feedback = None
    if args.feedback_db:
        if not args.host.is_loopback:
            parser.error("the feedback pilot requires a loopback address")
        if args.feedback_db.resolve().is_relative_to(ROOT / "docs"):
            parser.error("the feedback database must be outside the served directory")
        feedback = Feedback(args.feedback_db, [case["id"] for case in CATALOG["cases"]],
                            [style["id"] for style in CATALOG["styles"]])
    engine = Engine(args.model_dir, args.segmenter, args.bf16)
    handler = partial(Handler, directory=str(ROOT / "docs"))
    with ThreadingHTTPServer((str(args.host), args.port), handler) as server:
        host, port = server.server_address
        server.allowed_hosts = {f"{host}:{port}"}
        if args.host.is_loopback:
            server.allowed_hosts.add(f"localhost:{port}")
        if public_host:
            server.allowed_hosts.add(public_host)
        server.public_origin = args.public_origin
        server.quota = DailyQuota(args.segmenter.parent / "generation-quota.sqlite3", args.daily_limit) if public_host else None
        server.generation_lock = Lock()
        server.engine = engine
        server.feedback = feedback
        print(f"http://{host}:{port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
