#!/usr/bin/env python3
"""Run one read-only SELECT query against the course PostgreSQL server."""

import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import uuid


DEFAULT_HOST = "postgres.cs.rutgers.edu"


def _skip_trivia(sql, index):
    while index < len(sql):
        if sql[index].isspace():
            index += 1
        elif sql.startswith("--", index):
            newline = sql.find("\n", index + 2)
            index = len(sql) if newline == -1 else newline + 1
        elif sql.startswith("/*", index):
            depth = 1
            index += 2
            while index < len(sql) and depth:
                if sql.startswith("/*", index):
                    depth += 1
                    index += 2
                elif sql.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            if depth:
                raise ValueError("SQL contains an unterminated block comment.")
        else:
            break
    return index


def _skip_quoted(sql, index, quote, backslash_escapes=False):
    index += 1
    while index < len(sql):
        if backslash_escapes and sql[index] == "\\":
            index += 2
        elif sql[index] == quote:
            if index + 1 < len(sql) and sql[index + 1] == quote:
                index += 2
            else:
                return index + 1
        else:
            index += 1
    raise ValueError("SQL contains an unterminated quoted value or identifier.")


def _skip_dollar_quoted(sql, index):
    match = re.match(r"\$(?:[A-Za-z_][A-Za-z_0-9]*)?\$", sql[index:])
    if not match:
        return None
    delimiter = match.group(0)
    end = sql.find(delimiter, index + len(delimiter))
    if end == -1:
        raise ValueError("SQL contains an unterminated dollar-quoted value.")
    return end + len(delimiter)


def prepare_read_only_select(query):
    """Validate a single SELECT/WITH statement and wrap it in a read-only transaction."""
    if not query or not query.strip():
        raise ValueError("The SQL query cannot be empty.")

    start = _skip_trivia(query, 0)
    keyword = re.match(r"[A-Za-z_][A-Za-z_0-9]*", query[start:])
    if not keyword or keyword.group(0).upper() not in ("SELECT", "WITH"):
        raise ValueError("Only a SELECT query is allowed.")

    index = 0
    semicolon = None
    while index < len(query):
        if query.startswith("--", index):
            newline = query.find("\n", index + 2)
            index = len(query) if newline == -1 else newline + 1
        elif query.startswith("/*", index):
            index = _skip_trivia(query, index)
        elif query[index] in ("'", '"'):
            quote = query[index]
            escape_string = (
                quote == "'"
                and index > 0
                and query[index - 1] in ("e", "E")
                and (index == 1 or not (query[index - 2].isalnum() or query[index - 2] == "_"))
            )
            index = _skip_quoted(query, index, quote, escape_string)
        elif query[index] == "$":
            dollar_end = _skip_dollar_quoted(query, index)
            index = dollar_end if dollar_end is not None else index + 1
        elif query[index] == ";":
            semicolon = index
            if _skip_trivia(query, index + 1) != len(query):
                raise ValueError("Only one SQL statement is allowed.")
            break
        else:
            index += 1

    statement = query[:semicolon].rstrip() if semicolon is not None else query.rstrip()
    if not statement:
        raise ValueError("The SQL query cannot be empty.")
    return "BEGIN TRANSACTION READ ONLY;\n{}\n;\nCOMMIT;".format(statement)


def format_result_table(columns, rows):
    """Render structured query results as a readable, width-aware text table."""
    if not columns:
        return "(No columns returned.)"

    text_rows = [
        ["<NULL>" if value is None else str(value) for value in row]
        for row in rows
    ]
    widths = [
        max([len(str(column))] + [len(row[index]) for row in text_rows])
        for index, column in enumerate(columns)
    ]

    def format_row(values):
        return "| " + " | ".join(
            str(value).ljust(widths[index]) for index, value in enumerate(values)
        ) + " |"

    divider = "+-" + "-+-".join("-" * width for width in widths) + "-+"
    output = [divider, format_row(columns), divider]
    output.extend(format_row(row) for row in text_rows)
    output.extend([divider, "({} row{})".format(len(rows), "" if len(rows) == 1 else "s")])
    return "\n".join(output)


def _print_json_results(stdout, null_marker):
    try:
        records = list(csv.reader(io.StringIO(stdout, newline="")))
    except csv.Error as exc:
        raise ValueError("Could not parse CSV results from psql.") from exc
    if not records:
        raise ValueError("psql returned no result columns.")

    columns = records[0]
    rows = []
    for record in records[1:]:
        if len(record) != len(columns):
            raise ValueError("psql returned a malformed CSV result row.")
        rows.append([None if value == null_marker else value for value in record])
    json.dump({"columns": columns, "rows": rows}, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run one read-only SELECT query on the course PostgreSQL database."
    )
    parser.add_argument("query", help="one SQL SELECT query")
    parser.add_argument(
        "--json",
        action="store_true",
        help="print query columns and rows as JSON instead of an aligned table",
    )
    args = parser.parse_args(argv)

    try:
        query = prepare_read_only_select(args.query)
    except ValueError as exc:
        print("ERROR: {}".format(exc), file=sys.stderr)
        return 2

    psql = shutil.which("psql")
    if psql is None:
        print("ERROR: psql was not found on PATH; install the PostgreSQL client.", file=sys.stderr)
        return 2

    host = os.environ.get("PGHOST", DEFAULT_HOST)
    null_marker = "__ILAB_NULL_{}__".format(uuid.uuid4().hex)
    output_format = "csv" if args.json else "aligned"
    command = [
        psql,
        "-X",
        "-q",
        "-v",
        "ON_ERROR_STOP=1",
        "-P",
        "format={}".format(output_format),
        "-P",
        "pager=off",
    ]
    if args.json:
        command.extend(["-P", "null={}".format(null_marker)])
    command.extend(["-h", host, "-c", query])

    try:
        if args.json:
            result = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        else:
            result = subprocess.run(command, check=False)
    except OSError as exc:
        print("ERROR: Could not start psql: {}".format(exc), file=sys.stderr)
        return 2

    if result.returncode:
        detail = (getattr(result, "stderr", "") or "").strip()
        print(
            "ERROR: PostgreSQL query failed (psql exit code {}).{}".format(
                result.returncode,
                " " + detail if detail else "",
            ),
            file=sys.stderr,
        )
        return result.returncode
    if args.json:
        try:
            _print_json_results(result.stdout, null_marker)
        except ValueError as exc:
            print("ERROR: {}".format(exc), file=sys.stderr)
            return 2
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
