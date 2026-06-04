"""Local H5 app server for the A-share prediction model."""
from __future__ import annotations

import argparse
import json
import mimetypes
import socket
import sys
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from app_core import (
    PROJECT_ROOT,
    data_status,
    ensure_frontend_pack,
    export_data_pack_json,
    export_predictions_csv,
    load_data_pack,
)


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8780


def find_free_port(host: str, start_port: int, attempts: int = 30) -> int:
    for port in range(start_port, start_port + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"no free port from {start_port} to {start_port + attempts - 1}")


class LocalAppHandler(SimpleHTTPRequestHandler):
    server_version = "ASharePredictionLocal/1.0"

    def translate_path(self, path: str) -> str:
        path = urlparse(path).path
        path = unquote(path)
        if path in ("", "/"):
            return str(PROJECT_ROOT / "index.html")
        clean = path.lstrip("/")
        return str((PROJECT_ROOT / clean).resolve())

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send_bytes(self, body: bytes, content_type: str, status: int = 200, download_name: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.end_headers()
        self.wfile.write(body)

    def _send_head_only(self, content_length: int, content_type: str, status: int = 200, download_name: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(content_length))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.end_headers()

    def _send_json(self, data, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status=status)

    def _send_text(self, text: str, content_type: str = "text/plain; charset=utf-8", status: int = 200, download_name: str | None = None) -> None:
        self._send_bytes(text.encode("utf-8-sig" if download_name and download_name.endswith(".csv") else "utf-8"), content_type, status=status, download_name=download_name)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/health":
                self._send_json(data_status())
                return
            if path == "/api/data-pack":
                self._send_json(load_data_pack())
                return
            if path == "/api/export/predictions.csv":
                self._send_text(export_predictions_csv(), "text/csv; charset=utf-8", download_name="a_share_predictions.csv")
                return
            if path == "/api/export/latest_data_pack.json":
                self._send_text(export_data_pack_json(), "application/json; charset=utf-8", download_name="latest_data_pack.json")
                return
            if path == "/api/export/frontend-pack.js":
                ensure_frontend_pack()
                body = (PROJECT_ROOT / "data" / "latest_data_pack.js").read_bytes()
                self._send_bytes(body, "application/javascript; charset=utf-8", download_name="latest_data_pack.js")
                return
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=500)
            return

        target = Path(self.translate_path(self.path))
        if not str(target).startswith(str(PROJECT_ROOT.resolve())):
            self.send_error(HTTPStatus.FORBIDDEN, "Forbidden")
            return
        if target.is_dir():
            target = target / "index.html"
        if target.exists():
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            body = target.read_bytes()
            self._send_bytes(body, ctype)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "File not found")

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/health":
                body = json.dumps(data_status(), ensure_ascii=False, indent=2).encode("utf-8")
                self._send_head_only(len(body), "application/json; charset=utf-8")
                return
            if path == "/api/data-pack":
                body = json.dumps(load_data_pack(), ensure_ascii=False, indent=2).encode("utf-8")
                self._send_head_only(len(body), "application/json; charset=utf-8")
                return
            if path == "/api/export/predictions.csv":
                body = export_predictions_csv().encode("utf-8-sig")
                self._send_head_only(len(body), "text/csv; charset=utf-8", download_name="a_share_predictions.csv")
                return
            if path == "/api/export/latest_data_pack.json":
                body = export_data_pack_json().encode("utf-8")
                self._send_head_only(len(body), "application/json; charset=utf-8", download_name="latest_data_pack.json")
                return
        except Exception as exc:
            body = json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8")
            self._send_head_only(len(body), "application/json; charset=utf-8", status=500)
            return

        target = Path(self.translate_path(self.path))
        if not str(target).startswith(str(PROJECT_ROOT.resolve())):
            self.send_error(HTTPStatus.FORBIDDEN, "Forbidden")
            return
        if target.is_dir():
            target = target / "index.html"
        if target.exists():
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            self._send_head_only(target.stat().st_size, ctype)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "File not found")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[local-server] " + fmt % args + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()

    ensure_frontend_pack()
    port = find_free_port(args.host, args.port)
    server = ThreadingHTTPServer((args.host, port), LocalAppHandler)
    url = f"http://{args.host}:{port}"
    print(f"A股预测选股模型已启动: {url}")
    print("按 Ctrl+C 停止。")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")


if __name__ == "__main__":
    main()
