"""python -m producer  —  loopback only, no network service dependencies."""

import argparse
import json
import re
import secrets
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ziydia_live.core import ROOT, Access, Failure

from .boards import FIELDS
from .concepts import RECIPES
from .controls import inspect_draft, options
from .direction import GESTURES
from .knowledge import catalog
from .manager import Conflict, Manager
from .mandate import register
from .mastery import BLOCKERS, CONDITIONS
from .mastery import WEIGHTS as MASTERY
from .performance import MOTIONS, REFERENCE
from .permissions import catalog5
from .spec import AGENTS, AUDIENCES, CATEGORIES, LANGUAGES, MODES, STYLES

WEB = Path(__file__).parent / "web"
MIME = {
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}
SAMPLES = WEB.with_name("samples")
TRIALS = [
    [f"studio-{j}", {**b, "model_policy": "compare", "hosting": "reference"}]
    for j, b in enumerate(
        json.loads((SAMPLES / "eight.json").read_text(encoding="utf8")), 1
    )
]
TRIALS.append(
    [
        "canal",
        {
            "topic": "رنّة الفجر",
            "idea": (SAMPLES / "canal.txt").read_text(encoding="utf8").strip(),
            "goal": "من الحيرة إلى الفهم",
            "categories": ["fiction"],
            "hosting": "reference",
            "rhythm_mode": "suspense",
            "duration_mode": "reference",
            "panels": 75,
            "panel_mode": "fixed",
            "verbatim": True,
        },
    ]
)
OPTIONS = {
    "trials": TRIALS,
    **options(),
    "knowledge": catalog(),
    "gestures": GESTURES,
    "studio5": {
        **catalog5(),
        "recipes": [x[0] for x in RECIPES],
        "gestures": MOTIONS,
        "reference": REFERENCE,
    },
    "director": {
        "fields": FIELDS,
        "weights": MASTERY,
        "blockers": BLOCKERS,
        "conditions": CONDITIONS,
        "register": register(),
    },
    "rehearsals": json.loads(
        WEB.with_name("rehearsals.json").read_text(encoding="utf-8")
    ),
    "modes": MODES,
    "audiences": AUDIENCES,
    "languages": LANGUAGES,
    "styles": STYLES,
    "categories": CATEGORIES,
    "agents": AGENTS,
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, code=200, mime="application/json; charset=utf-8"):
        body = (
            data
            if isinstance(data, bytes)
            else json.dumps(data, ensure_ascii=False).encode("utf-8")
        )
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def route(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if (
            self.headers.get("Host") != host
            or self.headers.get("Origin", "http://" + host) != "http://" + host
        ):
            return self.send({}, 403)
        mgr = self.server.manager
        if self.command == "POST" and self.path in (
            "/api/measure/txt",
            "/api/measure/pdf",
            "/api/measure/docx",
        ):
            if (
                self.headers.get("X-Studio") != self.server.token
                or self.headers.get_content_type() != "application/octet-stream"
            ):
                return self.send({}, 403)
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 2_000_000:
                return self.send(
                    {"error": "حجم المسودة يجب أن يكون أقل من ٢ ميغابايت."}, 413
                )
            return self.send(
                inspect_draft(self.rfile.read(n), self.path.rsplit("/", 1)[1])
            )
        if self.command == "POST":
            if (
                self.path != "/api/command"
                or self.headers.get("X-Studio") != self.server.token
                or self.headers.get_content_type() != "application/json"
            ):
                return self.send({}, 403)
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 196608:
                return self.send({}, 413)
            try:
                data = json.loads(self.rfile.read(n).decode("utf-8"))
            except (ValueError, RecursionError):
                return self.send({"error": "طلب غير صالح."}, 400)
            return self.send(mgr.command(data))
        if self.path == "/":
            return self.send(
                (WEB / "index.html")
                .read_bytes()
                .replace(b"__TOKEN__", self.server.token.encode()),
                mime="text/html; charset=utf-8",
            )
        if self.path == "/api/options":
            return self.send(OPTIONS)
        if self.path == "/api/state":
            return self.send(mgr.snapshot())
        if m := re.fullmatch(
            r"/api/plans/(a01_[a-f0-9]{16})(?:/([1-9]\d{0,5}))?", self.path
        ):
            return self.send(mgr.read(m[1], int(m[2]) if m[2] else None))
        if re.fullmatch(r"/[a-zA-Z-]+\.[a-z0-9]+", self.path):
            file = WEB / self.path[1:]
            if file.suffix in MIME and file.is_file() and not file.is_symlink():
                return self.send(file.read_bytes(), mime=MIME[file.suffix])
        self.send({}, 404)

    def do_GET(self):
        self.connection.settimeout(10)
        try:
            self.route()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except Conflict as e:
            self.send({"error": str(e)}, 409)
        except (ValueError, TypeError) as e:
            self.send({"error": str(e)[:140]}, 400)
        except OSError:
            self.send({"error": "تعذّر إتمام الطلب المحلي. راجع مساحة التخزين."}, 500)

    do_POST = do_GET


def server(manager, port=0):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.manager = manager
    httpd.token = secrets.token_urlsafe()
    return httpd


def main():
    parser = argparse.ArgumentParser(description="StoryStudio A01")
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument(
        "--model", type=Path, help="Local Qwen Instruct GGUF (optional)"
    )
    parser.add_argument(
        "--shots-model", type=Path, help="Optional local GGUF for framing, with --model"
    )
    args = parser.parse_args()
    if args.shots_model and not args.model:
        parser.error("--shots-model requires --model")
    if not 0 <= args.port <= 65535:
        parser.error("Invalid port")
    root = ROOT / "work"
    try:
        with Access(root / "producer").lock():
            advisor = None
            if args.model:
                from .local import LocalAdvisor

                advisor = LocalAdvisor(args.model.resolve(strict=True))
            camera = advisor
            if args.shots_model and not args.shots_model.samefile(args.model):
                camera = LocalAdvisor(args.shots_model.resolve(strict=True))
            with server(Manager(root, advisor, camera), args.port) as httpd:
                url = f"http://127.0.0.1:{httpd.server_port}/"
                print(f"StoryStudio A01 | {url}   (Ctrl+C to exit)", flush=True)
                if not args.no_open:
                    webbrowser.open(url)
                httpd.serve_forever()
    except KeyboardInterrupt:
        return 0
    except Failure:
        print("StoryStudio A01 is already running.", file=sys.stderr)
        return 1
    except (ImportError, OSError, ValueError, Conflict) as e:
        print(f"StoryStudio A01 | {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
