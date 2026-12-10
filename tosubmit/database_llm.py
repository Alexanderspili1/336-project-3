#!/usr/bin/env python3
"""Generate SQL and database-result summaries with a local GGUF model."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import shlex
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

import paramiko
import sqlglot
from sqlglot import exp

if TYPE_CHECKING:
    from llama_cpp import Llama


_DLL_DIRECTORY_HANDLES = []
if os.name == "nt":
    for package_root in sys.path:
        nvidia_root = Path(package_root) / "nvidia"
        for relative_directory in ("cuda_runtime/bin", "cublas/bin"):
            dll_directory = nvidia_root / relative_directory
            if dll_directory.is_dir():
                _DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(str(dll_directory)))

from ilab_script import format_result_table, prepare_read_only_select


ROOT = Path(__file__).resolve().parent
DEFAULT_PROMPT_PATH = ROOT / "database_prompt.txt"
DEFAULT_MODEL_PATH = Path.home() / ".cache" / "models" / "qwen2.5-coder-3b-instruct-q5_k_m.gguf"
MODEL_PATH_ENV = "QWEN_GGUF_PATH"
DEFAULT_SSH_HOST = "ilab.cs.rutgers.edu"
REMOTE_RUNNER_COMMAND = 'python3 "$HOME/ilab_script.py"'
REMOTE_QUERY_TIMEOUT = 120
MAX_SUMMARY_ROWS = 100
MAX_SUMMARY_RESULT_CHARS = 12_000


class SQLExtractionError(ValueError):
    """Raised when a model response cannot be safely used as one SELECT."""

    def __init__(self, message: str, raw_response: str) -> None:
        super().__init__(message)
        self.raw_response = raw_response


class SSHConnectionError(RuntimeError):
    """Raised when an SSH connection cannot be established securely."""


class RemoteQueryError(RuntimeError):
    """Raised when the ILAB query runner returns an error."""


def load_schema_prompt(prompt_path: Path = DEFAULT_PROMPT_PATH) -> str:
    """Read the schema and SQL-generation instructions from the submitted prompt file."""
    try:
        return prompt_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError("Could not read SQL prompt file '{}': {}".format(prompt_path, exc)) from exc


def build_sql_messages(schema_prompt: str, question: str) -> list[dict[str, str]]:
    """Build chat messages for SQL generation from the prompt file and user question."""
    if not question or not question.strip():
        raise ValueError("Enter a question before generating SQL.")
    if not schema_prompt.strip():
        raise ValueError("The schema prompt cannot be empty.")
    return [
        {
            "role": "system",
            "content": (
                "You are a PostgreSQL query generator. Follow the schema and all "
                "read-only output rules exactly.\n\n{}".format(schema_prompt)
            ),
        },
        {
            "role": "user",
            "content": "Question:\n{}\n\nSQL:".format(question.strip()),
        },
    ]


def extract_select_query(raw_response: str) -> str:
    """Extract and validate one SELECT/WITH statement from model output."""
    if not raw_response or not raw_response.strip():
        raise SQLExtractionError("The model returned an empty response.", raw_response or "")

    response = raw_response.strip()
    if "```" in response:
        fences = re.findall(
            r"```(?:sql)?[ \t]*(?:\r?\n)?(.*?)\r?\n?```",
            response,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if response.count("```") != 2 or len(fences) != 1:
            raise SQLExtractionError(
                "The model response contains malformed or multiple code fences.",
                raw_response,
            )
        candidates = _sql_candidates(fences[0])
    else:
        candidates = _sql_candidates(response)

    last_error = SQLExtractionError(
        "The model must return exactly one read-only SELECT query.",
        raw_response,
    )
    for candidate in candidates:
        try:
            return _validate_select_query(candidate, raw_response)
        except SQLExtractionError as exc:
            last_error = exc
    raise last_error


def _sql_candidates(text: str) -> list[str]:
    """Find plausible SQL spans, allowing ordinary prose before or after a query."""
    start = re.search(r"\b(?:SELECT|WITH)\b", text, flags=re.IGNORECASE)
    if not start:
        return [text.strip()]
    candidates = []
    fragment = text[start.start():]
    boundaries = {len(fragment)}
    boundaries.update(match.end() for match in re.finditer(r";", fragment))
    for boundary in sorted(boundaries, reverse=True):
        candidate = fragment[:boundary].strip()
        trailing_text = fragment[boundary:].strip()
        if trailing_text and (
            ";" in trailing_text
            or re.search(
                r"\b(?:SELECT|WITH|INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|COPY)\b",
                trailing_text,
                flags=re.IGNORECASE,
            )
            or re.match(
                r"(?:WHERE|GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT|OFFSET|FETCH|"
                r"UNION|INTERSECT|EXCEPT|JOIN|LEFT|RIGHT|FULL|INNER|CROSS)\b",
                trailing_text,
                flags=re.IGNORECASE,
            )
        ):
            continue
        if candidate and candidate not in candidates:
            candidates.append(candidate)
    return candidates


def _validate_select_query(query: str, raw_response: str) -> str:
    """Enforce the read-only statement and table restrictions on one SQL candidate."""
    try:
        prepare_read_only_select(query)
        statements = [
            statement
            for statement in sqlglot.parse(query, read="postgres")
            if statement is not None and not isinstance(statement, exp.Semicolon)
        ]
    except ValueError as exc:
        raise SQLExtractionError(str(exc), raw_response) from exc
    except sqlglot.errors.ParseError as exc:
        raise SQLExtractionError("The model response is not valid PostgreSQL SQL.", raw_response) from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise SQLExtractionError(
            "The model must return exactly one read-only SELECT query.",
            raw_response,
        )
    statement = statements[0]
    if any(isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Merge)) for node in statement.walk()):
        raise SQLExtractionError("Write operations are not allowed in a SELECT query.", raw_response)

    cte_names = {cte.alias_or_name.casefold() for cte in statement.find_all(exp.CTE)}
    changed = False
    for table in statement.find_all(exp.Table):
        table_name = table.name.casefold()
        schema_name = table.db.casefold()
        if table_name == "preliminary" and schema_name in ("", "ais113"):
            if not schema_name:
                table.set("db", exp.to_identifier("ais113"))
                changed = True
        elif not schema_name and table_name in cte_names:
            continue
        else:
            raise SQLExtractionError(
                "Only the ais113.preliminary table and query-local CTEs are allowed.",
                raw_response,
            )
    return statement.sql(dialect="postgres") if changed else query


def summarize_result_rows(columns: list[str], rows: list[list[str | None]]) -> str:
    """Format a bounded number of rows for the model's answer-generation step."""
    summarized_rows = rows[:MAX_SUMMARY_ROWS]
    summary = format_result_table(columns, summarized_rows)
    if len(rows) > MAX_SUMMARY_ROWS:
        summary += "\n[Summary includes the first {} of {} result rows.]".format(
            MAX_SUMMARY_ROWS,
            len(rows),
        )
    return summary


def build_results_prompt(question: str, sql: str, results: str) -> str:
    """Build the second-stage prompt using the actual question, SQL, and result text."""
    if not question.strip():
        raise ValueError("The original question cannot be empty.")
    if not sql.strip():
        raise ValueError("The executed SQL cannot be empty.")
    if not results.strip():
        raise ValueError("Database results are required to summarize an answer.")
    summary_results = results.strip()
    if len(summary_results) > MAX_SUMMARY_RESULT_CHARS:
        cutoff = summary_results.rfind("\n", 0, MAX_SUMMARY_RESULT_CHARS)
        if cutoff < 1:
            cutoff = MAX_SUMMARY_RESULT_CHARS
        summary_results = (
            summary_results[:cutoff].rstrip()
            + "\n[Summary input truncated after {} characters.]".format(
                MAX_SUMMARY_RESULT_CHARS
            )
        )
    return (
        "Answer the user's question in one concise natural-language sentence "
        "using only the database results below. Do not return only a bare number "
        "or repeat the table without explaining what it means. "
        "Do not infer facts that are not shown in the results. If the results "
        "are empty, incomplete, or do not answer the question, say so plainly. "
        "Do not claim that a query succeeded beyond the result text provided.\n\n"
        "Original question:\n{}\n\n"
        "Executed SQL:\n{}\n\n"
        "Database results:\n{}\n\n"
        "Answer:"
    ).format(question.strip(), sql.strip(), summary_results)


def _completion_text(response: dict[str, Any]) -> str:
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("The local model returned an unexpected chat-completion response.") from exc
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("The local model returned no text.")
    return content


def generate_sql(model: Llama, schema_prompt: str, question: str) -> tuple[str, str]:
    """Return both the original model response and its validated SQL statement."""
    messages = build_sql_messages(schema_prompt, question)
    try:
        response = model.create_chat_completion(
            messages=messages,
            temperature=0.1,
            max_tokens=256,
        )
    except Exception as exc:
        raise RuntimeError("The local model failed while generating SQL.") from exc
    raw_response = _completion_text(response)
    return raw_response, extract_select_query(raw_response)


def generate_answer(model: Llama, question: str, sql: str, results: str) -> str:
    """Ask the local model to explain only the supplied database results."""
    messages = [
        {
            "role": "system",
            "content": (
                "You explain PostgreSQL query results accurately. Use only "
                "the question, SQL, and result text supplied by the user."
            ),
        },
        {
            "role": "user",
            "content": build_results_prompt(question, sql, results),
        },
    ]
    try:
        response = model.create_chat_completion(
            messages=messages,
            temperature=0.2,
            max_tokens=300,
        )
    except Exception as exc:
        raise RuntimeError("The local model failed while summarizing the results.") from exc
    return _completion_text(response).strip()


def load_model(
    model_path: Path | str | None = None,
    context_size: int = 4096,
    threads: int | None = None,
    gpu_layers: int = -1,
) -> Llama:
    """Load the selected local GGUF model, with the path configurable by environment."""
    configured_path = model_path or os.environ.get(MODEL_PATH_ENV) or DEFAULT_MODEL_PATH
    path = Path(configured_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(
            "GGUF model not found at '{}'. Set {} to its path.".format(path, MODEL_PATH_ENV)
        )
    if context_size < 512:
        raise ValueError("Model context size must be at least 512 tokens.")
    cpu_threads = threads or max(1, (os.cpu_count() or 2) - 1)
    try:
        from llama_cpp import Llama
    except (ImportError, OSError, RuntimeError) as exc:
        raise RuntimeError(
            "Could not import llama-cpp-python. Install the packages in requirements.txt "
            "and the matching platform runtime dependencies."
        ) from exc
    return Llama(
        model_path=str(path),
        n_ctx=context_size,
        n_threads=cpu_threads,
        n_gpu_layers=gpu_layers,
        verbose=False,
    )


def connect_ssh(host: str, username: str, password: str, port: int = 22) -> paramiko.SSHClient:
    """Connect to ILAB while requiring a known and verified SSH host key."""
    if not host.strip():
        raise ValueError("The ILAB SSH host cannot be empty.")
    if not username.strip():
        raise ValueError("The ILAB username cannot be empty.")
    if not password:
        raise ValueError("The ILAB SSH password cannot be empty.")

    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    try:
        client.connect(
            hostname=host,
            port=port,
            username=username,
            password=password,
            allow_agent=False,
            look_for_keys=False,
            timeout=20,
            banner_timeout=20,
            auth_timeout=20,
        )
    except paramiko.BadHostKeyException as exc:
        client.close()
        raise SSHConnectionError(
            "The ILAB host key did not match the saved known-hosts entry. Verify the host key before reconnecting."
        ) from exc
    except paramiko.AuthenticationException as exc:
        client.close()
        raise SSHConnectionError(
            "ILAB SSH authentication failed. Check the NetID and password or required university authentication."
        ) from exc
    except paramiko.SSHException as exc:
        client.close()
        raise SSHConnectionError(
            "The SSH connection or host-key check failed. Confirm the host and that its key is saved in known_hosts."
        ) from exc
    except OSError as exc:
        client.close()
        raise SSHConnectionError(
            "Could not reach the ILAB SSH host. Check the hostname and network connection."
        ) from exc
    return client


def execute_remote_query(ssh_client: paramiko.SSHClient, sql: str) -> str:
    """Run a validated query through the independently usable ILAB script."""
    query = extract_select_query(sql)
    command = "{} {}".format(REMOTE_RUNNER_COMMAND, shlex.quote(query))
    output = _execute_remote_command(ssh_client, command)
    if not output.strip():
        raise RemoteQueryError("The ILAB query runner returned no result table.")
    return output.rstrip()


def execute_remote_query_data(
    ssh_client: paramiko.SSHClient,
    sql: str,
) -> dict[str, Any]:
    """Run a validated query and return structured columns, rows, and display text."""
    query = extract_select_query(sql)
    command = "{} {} --json".format(REMOTE_RUNNER_COMMAND, shlex.quote(query))
    try:
        output = _execute_remote_command(ssh_client, command)
    except RemoteQueryError as exc:
        detail = str(exc)
        if "--json" in detail and "unrecognized arguments" in detail:
            raise RemoteQueryError(
                "The ILAB runner at ~/ilab_script.py is outdated and does not support --json. "
                "Copy the current tosubmit/ilab_script.py to your ILAB home directory, then retry."
            ) from exc
        raise
    try:
        result = json.loads(output)
    except json.JSONDecodeError as exc:
        raise RemoteQueryError("The ILAB query runner returned invalid structured results.") from exc

    columns = result.get("columns") if isinstance(result, dict) else None
    rows = result.get("rows") if isinstance(result, dict) else None
    if (
        not isinstance(columns, list)
        or not all(isinstance(column, str) for column in columns)
        or not isinstance(rows, list)
        or any(
            not isinstance(row, list)
            or len(row) != len(columns)
            or any(value is not None and not isinstance(value, str) for value in row)
            for row in rows
        )
    ):
        raise RemoteQueryError("The ILAB query runner returned malformed structured results.")
    return {
        "columns": columns,
        "rows": rows,
        "display": format_result_table(columns, rows),
    }


def _execute_remote_command(ssh_client: paramiko.SSHClient, command: str) -> str:
    try:
        _stdin, stdout, stderr = ssh_client.exec_command(command, timeout=REMOTE_QUERY_TIMEOUT)
        output = stdout.read().decode("utf-8", errors="replace")
        error_output = stderr.read().decode("utf-8", errors="replace")
        exit_code = stdout.channel.recv_exit_status()
    except (paramiko.SSHException, OSError, EOFError) as exc:
        raise RemoteQueryError("The SSH session failed while running the ILAB query.") from exc

    if exit_code != 0:
        detail = error_output.strip() or "ILAB query runner exited with status {}.".format(exit_code)
        raise RemoteQueryError(detail)
    return output


def process_question(
    model: Llama,
    schema_prompt: str,
    run_query: Callable[[str], str],
    question: str,
    debug: bool = False,
    output_fn: Callable[[str], Any] = print,
) -> bool:
    """Generate, execute, and explain one question; return whether it succeeded."""
    try:
        raw_response, sql = generate_sql(model, schema_prompt, question)
        if debug:
            output_fn("Original model response:\n{}".format(raw_response))
        output_fn("Generated SQL:\n{}".format(sql))
        results = run_query(sql)
        output_fn("Database results:\n{}".format(results))
        answer = generate_answer(model, question, sql, results)
        output_fn("LLM answer:\n{}".format(answer))
    except SQLExtractionError as exc:
        output_fn("ERROR: {}".format(exc))
        if debug:
            output_fn("Original model response:\n{}".format(exc.raw_response))
        return False
    except (RemoteQueryError, RuntimeError, ValueError, OSError) as exc:
        output_fn("ERROR: {}".format(exc))
        return False
    return True


def interactive_loop(
    model: Llama,
    schema_prompt: str,
    run_query: Callable[[str], str],
    debug: bool = False,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], Any] = print,
) -> None:
    """Continue asking questions until the user enters exactly 'exit'."""
    while True:
        try:
            question = input_fn("Ask a database question (or type exit): ")
        except EOFError:
            output_fn("\nInput ended; exiting.")
            return
        if question == "exit":
            output_fn("Goodbye.")
            return
        if not question.strip():
            output_fn("ERROR: Enter a question, or type the exact string exit to quit.")
            continue
        process_question(model, schema_prompt, run_query, question, debug, output_fn)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Ask natural-language questions of the ILAB PostgreSQL database."
    )
    parser.add_argument("--model", type=Path, help="path to the local GGUF model")
    parser.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT_PATH, help="schema prompt file")
    parser.add_argument("--host", default=os.environ.get("ILAB_HOST", DEFAULT_SSH_HOST), help="ILAB SSH host")
    parser.add_argument("--question", help="run one question, then exit; omit for interactive mode")
    parser.add_argument("--debug", action="store_true", help="print the original model response")
    args = parser.parse_args(argv)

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

    run_query = lambda sql: execute_remote_query(ssh_client, sql)
    try:
        if args.question is not None:
            succeeded = process_question(model, schema_prompt, run_query, args.question, args.debug)
            return 0 if succeeded else 1
        interactive_loop(model, schema_prompt, run_query, args.debug)
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted; exiting.")
        return 130
    finally:
        ssh_client.close()


if __name__ == "__main__":
    sys.exit(main())
