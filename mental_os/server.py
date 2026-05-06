"""Small Python 3.9 HTTP server for the Mental OS first version."""

import argparse
import json
import mimetypes
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Mapping
from urllib.parse import unquote

from mental_os.analysis import analyze_text
from mental_os.llm import MentalOSConfigurationError, MentalOSLLMError
from mental_os.schema import validate_user_input


ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"


class MentalRequestHandler(BaseHTTPRequestHandler):
    server_version = "MentalOS/0.1"

    def do_GET(self) -> None:
        if self.path == "/" or self.path.startswith("/?"):
            self._serve_file(WEB_DIR / "index.html")
            return

        requested = unquote(self.path.split("?", 1)[0]).lstrip("/")
        safe_path = (WEB_DIR / requested).resolve()
        if not str(safe_path).startswith(str(WEB_DIR.resolve())):
            self._json_response({"error": "Forbidden"}, HTTPStatus.FORBIDDEN)
            return

        self._serve_file(safe_path)

    def do_POST(self) -> None:
        if self.path != "/api/analyze":
            self._json_response({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            return

        try:
            payload = self._read_json_body()
        except ValueError as exc:
            self._json_response({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        raw_input = payload.get("raw_input")
        validation = validate_user_input(raw_input)
        if not validation["ok"]:
            self._json_response({"error": validation["error"]}, HTTPStatus.BAD_REQUEST)
            return

        try:
            result = analyze_text(raw_input.strip())
        except MentalOSConfigurationError as exc:
            self._json_response({"error": str(exc)}, HTTPStatus.SERVICE_UNAVAILABLE)
            return
        except MentalOSLLMError:
            self._json_response(
                {"error": "模型服务暂时没有返回稳定结构。请稍后重试，或切换到 mock 模式排查配置。"},
                HTTPStatus.BAD_GATEWAY,
            )
            return
        except ValueError as exc:
            self._json_response({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        self._json_response(result, HTTPStatus.OK)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _read_json_body(self) -> Dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            raise ValueError("请求内容为空。")
        if content_length > 8192:
            raise ValueError("请求内容过长。")

        raw_body = self.rfile.read(content_length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("JSON 格式不正确。") from exc
        if not isinstance(payload, dict):
            raise ValueError("请求内容必须是 JSON 对象。")
        return payload

    def _serve_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self._json_response({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json_response(self, payload: Mapping[str, Any], status: HTTPStatus) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = ThreadingHTTPServer((host, port), MentalRequestHandler)
    _safe_print(f"Mental OS running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _safe_print("\nMental OS stopped.")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Mental OS local web server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8765, type=int)
    args = parser.parse_args()
    run(host=args.host, port=args.port)


def _safe_print(message: str) -> None:
    try:
        print(message)
    except Exception:
        return


if __name__ == "__main__":
    try:
        main()
    except Exception:
        (ROOT_DIR / "server.err.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise
