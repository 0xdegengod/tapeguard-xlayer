"""Local web UI and JSON API for TapeGuard. Read-only; no wallet, no keys, no transactions."""

from __future__ import annotations

import argparse
import json
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .deweb import audit_site
from .policy import evaluate_preset
from .rpc import XLayerRPC
from .tapeout import policy_check, resolve_input, verify_circuit

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
DEFAULT_PROCESSOR = "0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355"  # OrderGuard on X Layer
DEFAULT_CIRCUIT_ID = 3
DEFAULT_SITE = "6.2.272.tape"
RPC = XLayerRPC()
RPC_LOCK = threading.Lock()


def _json(handler: BaseHTTPRequestHandler, payload: Any, status: int = 200) -> None:
    body = json.dumps(payload, indent=2, default=str).encode("utf-8")
    handler.send_response(status)
    handler.send_header("content-type", "application/json; charset=utf-8")
    handler.send_header("content-length", str(len(body)))
    handler.send_header("cache-control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def _error(handler: BaseHTTPRequestHandler, message: str, status: int = 400) -> None:
    _json(handler, {"error": message}, status)


def _one(query: dict[str, list[str]], key: str, default: str | None = None) -> str:
    values = query.get(key)
    if values:
        return values[0]
    if default is None:
        raise ValueError(f"missing {key}")
    return default


def _int(query: dict[str, list[str]], key: str, default: int) -> int:
    return int(_one(query, key, str(default)))


def _signals(raw: str) -> list[bool]:
    values = []
    for part in raw.split(","):
        part = part.strip().lower()
        if part in {"1", "true", "yes", "on", "allow"}:
            values.append(True)
        elif part in {"0", "false", "no", "off", "deny"}:
            values.append(False)
        elif part:
            raise ValueError(f"bad signal value: {part}")
    return values


class Handler(BaseHTTPRequestHandler):
    server_version = "TapeGuard/0.1"

    def log_message(self, format: str, *args: Any) -> None:  # keep demo output clean
        return

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        try:
            if parsed.path == "/api/health":
                with RPC_LOCK:
                    _json(self, {"ok": True, "chain_id": 196, "block": RPC.eth_block_number(), "endpoints": len(RPC.endpoints)})
                return
            if parsed.path == "/api/resolve":
                raw = _one(query, "input")
                with RPC_LOCK:
                    _json(self, asdict(resolve_input(RPC, raw)))
                return
            if parsed.path == "/api/circuit":
                processor = _one(query, "processor", DEFAULT_PROCESSOR)
                circuit_id = _int(query, "id", DEFAULT_CIRCUIT_ID)
                rows = min(64, max(1, _int(query, "rows", 32)))
                with RPC_LOCK:
                    _json(self, verify_circuit(RPC, processor, circuit_id, rows))
                return
            if parsed.path == "/api/policy":
                preset = _one(query, "preset", "majority-3")
                processor = _one(query, "processor", DEFAULT_PROCESSOR)
                circuit_id = _int(query, "id", DEFAULT_CIRCUIT_ID)
                signals = _signals(_one(query, "signals", "1,1,0"))
                if preset == "raw":
                    with RPC_LOCK:
                        _json(self, policy_check(RPC, processor, circuit_id, signals))
                else:
                    with RPC_LOCK:
                        _json(self, evaluate_preset(RPC, preset, signals, processor, circuit_id))
                return
            if parsed.path == "/api/audit":
                raw = _one(query, "input", _one(query, "container", DEFAULT_SITE))
                with RPC_LOCK:
                    resolution = resolve_input(RPC, raw)
                    container = resolution.container
                    if not container:
                        raise ValueError("input did not resolve to a container")
                    result = audit_site(RPC, container, min(50, max(1, _int(query, "files", 20))))
                    result["resolution"] = asdict(resolution)
                    _json(self, result)
                return
            self._static(parsed.path)
        except Exception as exc:
            _error(self, str(exc), 500)

    def _static(self, path: str) -> None:
        if path in {"", "/"}:
            path = "/index.html"
        relative = path.lstrip("/")
        target = (WEB_DIR / relative).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            _error(self, "not found", 404)
            return
        content_types = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".json": "application/json"}
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("content-type", content_types.get(target.suffix.lower(), "application/octet-stream"))
        self.send_header("content-length", str(len(body)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description="TapeGuard local read-only X Layer monitor")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"TapeGuard: http://{args.host}:{args.port}")
    print(f"Default site: {DEFAULT_SITE}")
    print(f"Default policy circuit: {DEFAULT_PROCESSOR}#{DEFAULT_CIRCUIT_ID}")
    server.serve_forever()


if __name__ == "__main__":
    main()
