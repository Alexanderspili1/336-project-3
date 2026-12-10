#!/usr/bin/env python3
"""Serve a loopback-only React interface for the local HMDA assistant."""

from __future__ import annotations

import argparse
import getpass
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from database_llm import (
    DEFAULT_PROMPT_PATH,
    DEFAULT_SSH_HOST,
    RemoteQueryError,
    SQLExtractionError,
    SSHConnectionError,
    connect_ssh,
    execute_remote_query_data,
    generate_answer,
    generate_sql,
    load_model,
    load_schema_prompt,
    summarize_result_rows,
)


ROOT = Path(__file__).resolve().parent
FRONTEND_DIST = ROOT / "frontend" / "dist"
MAX_REQUEST_BYTES = 16_384
MAX_QUESTION_LENGTH = 2_000


def process_web_question(model: Any, schema_prompt: str, ssh_client: Any, question: Any) -> dict[str, Any]:
    """Run one question and return only the data the browser needs to display."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Enter a database question.")
    if len(question) > MAX_QUESTION_LENGTH:
        raise ValueError("The question is too long; keep it under 2,000 characters.")

    _raw_response, sql = generate_sql(model, schema_prompt, question)
    result = execute_remote_query_data(ssh_client, sql)
    summary_results = summarize_result_rows(result["columns"], result["rows"])
    answer = generate_answer(model, question, sql, summary_results)
    return {
        "question": question,
        "sql": sql,
        "columns": result["columns"],
        "rows": result["rows"],
        "result_text": result["display"],
        "answer": answer,
    }


def make_request_handler(model: Any, schema_prompt: str, ssh_client: Any):
    class RequestHandler(BaseHTTPRequestHandler):
        server_version = "HMDAAssistant/1.0"

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _host_is_local(self) -> bool:
            allowed = {
                "127.0.0.1:{}".format(self.server.server_port),
                "localhost:{}".format(self.server.server_port),
            }
            return self.headers.get("Host", "") in allowed

        def do_GET(self) -> None:
            request_path = urlsplit(self.path).path
            if request_path == "/api/health":
                self._send_json(200, {"status": "ok"})
                return

            if not self._host_is_local():
                self.send_error(403, "Only local browser requests are allowed.")
                return

            relative_path = unquote(request_path).lstrip("/") or "index.html"
            root = FRONTEND_DIST.resolve()
            candidate = (root / relative_path).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                self.send_error(404)
                return

            if candidate.is_dir():
                candidate = candidate / "index.html"
            if not candidate.is_file():
                self.send_error(
                    404,
                    "Frontend build not found. Run `npm ci` and `npm run build` in tosubmit/frontend.",
                )
                return

            content_type, _encoding = mimetypes.guess_type(str(candidate))
            body = candidate.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            if urlsplit(self.path).path != "/api/query":
                self.send_error(404)
                return
            if not self._host_is_local():
                self.send_error(403, "Only local browser requests are allowed.")
                return
            origin = self.headers.get("Origin")
            if origin and origin not in {
                "http://127.0.0.1:{}".format(self.server.server_port),
                "http://localhost:{}".format(self.server.server_port),
            }:
                self.send_error(403, "Cross-origin requests are not allowed.")
                return

            try:
                content_length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self._send_json(400, {"error": "A valid Content-Length header is required."})
                return
            if content_length < 0 or content_length > MAX_REQUEST_BYTES:
                self._send_json(413, {"error": "The request body is too large."})
                return

            try:
                payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"error": "Request body must be valid JSON."})
                return
            if not isinstance(payload, dict):
                self._send_json(400, {"error": "Request body must be a JSON object."})
                return

            try:
                response = process_web_question(
                    model,
                    schema_prompt,
                    ssh_client,
                    payload.get("question"),
                )
            except SQLExtractionError as exc:
                self._send_json(422, {"error": str(exc)})
                return
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except RemoteQueryError as exc:
                self._send_json(502, {"error": str(exc)})
                return
            except RuntimeError as exc:
                self._send_json(502, {"error": str(exc)})
                return

            self._send_json(200, response)

        def log_message(self, format_string: str, *args: Any) -> None:
            super().log_message(format_string, *args)

    return RequestHandler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the local browser interface for the ILAB database assistant."
    )
    parser.add_argument("--model", type=Path, help="path to the local GGUF model")
    parser.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT_PATH, help="schema prompt file")
    parser.add_argument("--host", default=DEFAULT_SSH_HOST, help="ILAB SSH host")
    parser.add_argument("--port", type=int, default=8000, help="local browser port")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        schema_prompt = load_schema_prompt(args.prompt)
        model = load_model(args.model)
    except (FileNotFoundError, RuntimeError, ValueError, OSError) as exc:
        print("ERROR: {}".format(exc), file=sys.stderr)
        return 1

    host = input("ILAB SSH host [{}]: ".format(args.host)).strip() or args.host
    default_username = os.environ.get("ILAB_USERNAME", "")
    username = input(
        "ILAB username{}: ".format(" [{}]".format(default_username) if default_username else "")
    ).strip() or default_username
    if not username:
        print("ERROR: An ILAB username is required.", file=sys.stderr)
        return 1
    password = getpass.getpass("ILAB SSH password: ")
    try:
        ssh_client = connect_ssh(host, username, password)
    except (SSHConnectionError, ValueError) as exc:
        print("ERROR: {}".format(exc), file=sys.stderr)
        return 1
    del password

    try:
        server = HTTPServer(
            ("127.0.0.1", args.port),
            make_request_handler(model, schema_prompt, ssh_client),
        )
    except OSError as exc:
        ssh_client.close()
        print(
            "ERROR: Could not start the local web server on port {}: {}".format(args.port, exc),
            file=sys.stderr,
        )
        return 1
    print("Web interface: http://127.0.0.1:{}".format(server.server_port))
    print("SSH credentials remain in this terminal and are not sent to the browser.")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web server.")
    finally:
        server.server_close()
        ssh_client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
