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

from engine import Engine
from plans import pick_styles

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

    def do_GET(self):
        if not self.allowed_host():
            self.send_error(403)
        elif self.path == "/api/status":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ready":true}')
        else:
            super().do_GET()

    def do_POST(self):
        if not self.allowed_host():
            return self.send_error(403)
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + self.headers["Host"]:
            return self.send_error(403)
        if self.path != "/api/generate":
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_error(400)
        if not 0 < length <= MAX_BODY:
            return self.send_error(413)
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
                    answers[question["id"]] not in question["options"] for question in QUESTIONS
                ):
                    raise ValueError
                data = base64.b64decode(request["photo"], validate=True)
                reference = base64.b64decode(request["reference"], validate=True)
            except (ValueError, AttributeError, TypeError, KeyError, binascii.Error):
                return emit({"type": "error", "message": "顔写真と髪型写真を選び、すべての質問に回答してください。"})
            prepared = self.server.engine.prepare(data)
            reference_length, hair_color = self.server.engine.reference_features(reference)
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
    args = parser.parse_args()
    if args.host not in ipaddress.IPv4Network("127.0.0.0/8") and not any(
        args.host in ipaddress.IPv4Network(network) for network in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")
    ):
        parser.error("--host must be loopback or the PC's private IPv4 address")
    engine = Engine(args.model_dir, args.segmenter, args.bf16)
    handler = partial(Handler, directory=str(ROOT / "docs"))
    with ThreadingHTTPServer((str(args.host), args.port), handler) as server:
        host, port = server.server_address
        server.allowed_hosts = {f"{host}:{port}"}
        if args.host.is_loopback:
            server.allowed_hosts.add(f"localhost:{port}")
        server.generation_lock = Lock()
        server.engine = engine
        print(f"http://{host}:{port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
