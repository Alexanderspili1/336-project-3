import json
import sys
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen


SUBMISSION_DIR = Path(__file__).resolve().parents[1] / "tosubmit"
sys.path.insert(0, str(SUBMISSION_DIR))
import database_llm
import ilab_script
import web_app


class StructuredResultTests(unittest.TestCase):
    def test_formats_wide_table_and_empty_results(self):
        wide_column = "a_very_wide_column_name"
        table = ilab_script.format_result_table(
            ["id", wide_column],
            [["1", "a long cell value"], ["2", None]],
        )
        self.assertIn(wide_column, table)
        self.assertIn("a long cell value", table)
        self.assertIn("<NULL>", table)
        self.assertIn("(2 rows)", table)

        empty_table = ilab_script.format_result_table(["id"], [])
        self.assertIn("| id |", empty_table)
        self.assertIn("(0 rows)", empty_table)

    @patch("ilab_script.subprocess.run")
    @patch("ilab_script.shutil.which", return_value="psql")
    def test_ilab_json_mode_outputs_columns_and_empty_rows(self, _which, run):
        run.return_value.returncode = 0
        run.return_value.stdout = "application_count\n"
        run.return_value.stderr = ""
        output = []
        with patch.object(ilab_script.sys, "stdout") as stdout:
            stdout.write.side_effect = output.append
            result = ilab_script.main(["SELECT COUNT(*) FROM ais113.preliminary", "--json"])

        self.assertEqual(result, 0)
        self.assertEqual(
            json.loads("".join(output)),
            {"columns": ["application_count"], "rows": []},
        )
        command = run.call_args.args[0]
        self.assertIn("format=csv", command)
        self.assertTrue(run.call_args.kwargs["capture_output"])

    def test_csv_json_serialization_preserves_quoted_values_and_nulls(self):
        output = []
        with patch.object(ilab_script.sys, "stdout") as stdout:
            stdout.write.side_effect = output.append
            ilab_script._print_json_results(
                'note,value\n"line one\nline two","a,b"\nempty,__ILAB_NULL__\n',
                "__ILAB_NULL__",
            )

        self.assertEqual(
            json.loads("".join(output)),
            {
                "columns": ["note", "value"],
                "rows": [["line one\nline two", "a,b"], ["empty", None]],
            },
        )

    def test_remote_structured_results_are_validated_and_formatted(self):
        ssh_client = Mock()
        stdout = Mock()
        stdout.read.return_value = b'{"columns":["value"],"rows":[["42"]]}'
        stdout.channel.recv_exit_status.return_value = 0
        stderr = Mock()
        stderr.read.return_value = b""
        ssh_client.exec_command.return_value = (Mock(), stdout, stderr)

        result = database_llm.execute_remote_query_data(ssh_client, "SELECT 42 AS value;")

        self.assertEqual(result["columns"], ["value"])
        self.assertEqual(result["rows"], [["42"]])
        self.assertIn("42", result["display"])
        self.assertIn("--json", ssh_client.exec_command.call_args.args[0])

    def test_remote_structured_results_reject_malformed_rows(self):
        ssh_client = Mock()
        stdout = Mock()
        stdout.read.return_value = b'{"columns":["a","b"],"rows":[["only one"]]}'
        stdout.channel.recv_exit_status.return_value = 0
        stderr = Mock()
        stderr.read.return_value = b""
        ssh_client.exec_command.return_value = (Mock(), stdout, stderr)

        with self.assertRaises(database_llm.RemoteQueryError):
            database_llm.execute_remote_query_data(ssh_client, "SELECT 1 AS a, 2 AS b;")

    def test_outdated_remote_runner_gets_an_actionable_error(self):
        ssh_client = Mock()
        stdout = Mock()
        stdout.read.return_value = b""
        stdout.channel.recv_exit_status.return_value = 2
        stderr = Mock()
        stderr.read.return_value = b"usage: ilab_script.py [-h] query\nerror: unrecognized arguments: --json"
        ssh_client.exec_command.return_value = (Mock(), stdout, stderr)

        with self.assertRaisesRegex(database_llm.RemoteQueryError, "outdated.*does not support --json"):
            database_llm.execute_remote_query_data(ssh_client, "SELECT 1;")


class WebQuestionTests(unittest.TestCase):
    @patch("web_app.generate_answer", return_value="There are 42 rows.")
    @patch(
        "web_app.execute_remote_query_data",
        return_value={
            "columns": ["count"],
            "rows": [["42"]],
            "display": "| count |\n| 42 |",
        },
    )
    @patch("web_app.generate_sql", return_value=("SELECT 42;", "SELECT 42;"))
    def test_question_response_contains_results_and_explanation(
        self,
        generate_sql,
        execute_query,
        generate_answer,
    ):
        response = web_app.process_web_question(
            Mock(),
            "schema",
            Mock(),
            "How many?",
        )

        self.assertEqual(response["question"], "How many?")
        self.assertEqual(response["sql"], "SELECT 42;")
        self.assertEqual(response["rows"], [["42"]])
        self.assertEqual(response["answer"], "There are 42 rows.")
        execute_query.assert_called_once()
        generate_answer.assert_called_once_with(
            generate_sql.call_args.args[0],
            "How many?",
            "SELECT 42;",
            ilab_script.format_result_table(["count"], [["42"]]),
        )
        self.assertNotIn("password", json.dumps(response).lower())

    @patch("web_app.generate_answer", return_value="The results are available.")
    @patch(
        "web_app.execute_remote_query_data",
        return_value={
            "columns": ["value"],
            "rows": [[str(index)] for index in range(database_llm.MAX_SUMMARY_ROWS + 1)],
            "display": "all rows",
        },
    )
    @patch("web_app.generate_sql", return_value=("SELECT value;", "SELECT value;"))
    def test_summary_receives_only_the_configured_number_of_rows(
        self,
        _generate_sql,
        _execute_query,
        generate_answer,
    ):
        response = web_app.process_web_question(
            Mock(),
            "schema",
            Mock(),
            "List values.",
        )

        self.assertEqual(len(response["rows"]), database_llm.MAX_SUMMARY_ROWS + 1)
        summary = generate_answer.call_args.args[3]
        self.assertIn("first 100 of 101 result rows", summary)
        self.assertNotIn("| 100 |", summary)

    def test_question_validation_rejects_empty_and_overlong_input(self):
        for question in ("  ", "x" * (web_app.MAX_QUESTION_LENGTH + 1), None):
            with self.subTest(question=question):
                with self.assertRaises(ValueError):
                    web_app.process_web_question(Mock(), "schema", Mock(), question)

    def test_api_returns_structured_result_without_credentials(self):
        payload = {
            "question": "How many?",
            "sql": "SELECT 42;",
            "columns": ["count"],
            "rows": [["42"]],
            "result_text": "count: 42",
            "answer": "There are 42 rows.",
        }
        with patch("web_app.process_web_question", return_value=payload):
            server = HTTPServer(
                ("127.0.0.1", 0),
                web_app.make_request_handler(Mock(), "schema", Mock()),
            )
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                body = json.dumps({"question": "How many?"}).encode("utf-8")
                request = Request(
                    "http://127.0.0.1:{}/api/query".format(server.server_port),
                    data=body,
                    headers={"Content-Type": "application/json"},
                )
                with urlopen(request, timeout=3) as response:
                    result = json.loads(response.read().decode("utf-8"))
                self.assertEqual(result, payload)
                self.assertNotIn("password", json.dumps(result).lower())
            finally:
                server.shutdown()
                worker.join(timeout=3)
                server.server_close()

    def test_api_rejects_cross_origin_post(self):
        server = HTTPServer(
            ("127.0.0.1", 0),
            web_app.make_request_handler(Mock(), "schema", Mock()),
        )
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            body = json.dumps({"question": "How many?"}).encode("utf-8")
            request = Request(
                "http://127.0.0.1:{}/api/query".format(server.server_port),
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Origin": "https://example.invalid",
                },
            )
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=3)
            self.assertEqual(caught.exception.code, 403)
        finally:
            server.shutdown()
            worker.join(timeout=3)
            server.server_close()

    def test_api_returns_safe_sql_extraction_error(self):
        with patch(
            "web_app.process_web_question",
            side_effect=database_llm.SQLExtractionError(
                "The model must return exactly one read-only SELECT query.",
                "private raw model response",
            ),
        ):
            server = HTTPServer(
                ("127.0.0.1", 0),
                web_app.make_request_handler(Mock(), "schema", Mock()),
            )
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                body = json.dumps({"question": "How many?"}).encode("utf-8")
                request = Request(
                    "http://127.0.0.1:{}/api/query".format(server.server_port),
                    data=body,
                    headers={"Content-Type": "application/json"},
                )
                with self.assertRaises(HTTPError) as caught:
                    urlopen(request, timeout=3)
                self.assertEqual(caught.exception.code, 422)
                response = json.loads(caught.exception.read().decode("utf-8"))
                self.assertIn("read-only SELECT", response["error"])
                self.assertNotIn("private raw model response", json.dumps(response))
            finally:
                server.shutdown()
                worker.join(timeout=3)
                server.server_close()


if __name__ == "__main__":
    unittest.main()
