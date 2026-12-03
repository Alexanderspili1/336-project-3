import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


SUBMISSION_DIR = Path(__file__).resolve().parents[1] / "tosubmit"
sys.path.insert(0, str(SUBMISSION_DIR))
import database_llm


class FakeChannel:
    def __init__(self, exit_code):
        self.exit_code = exit_code

    def recv_exit_status(self):
        return self.exit_code


class FakeStream:
    def __init__(self, text, exit_code=0):
        self.text = text.encode("utf-8")
        self.channel = FakeChannel(exit_code)

    def read(self):
        return self.text


class SSHConnectionTests(unittest.TestCase):
    @patch("database_llm.paramiko.SSHClient")
    def test_connects_with_verified_host_keys_and_runtime_password(self, ssh_client_type):
        ssh_client = ssh_client_type.return_value
        connected = database_llm.connect_ssh("ilab.cs.rutgers.edu", "ais113", "example-password")
        self.assertIs(connected, ssh_client)
        ssh_client.load_system_host_keys.assert_called_once_with()
        policy = ssh_client.set_missing_host_key_policy.call_args.args[0]
        self.assertIsInstance(policy, database_llm.paramiko.RejectPolicy)
        self.assertEqual(
            ssh_client.connect.call_args.kwargs["password"],
            "example-password",
        )
        self.assertFalse(ssh_client.connect.call_args.kwargs["look_for_keys"])
        self.assertFalse(ssh_client.connect.call_args.kwargs["allow_agent"])

    @patch("database_llm.paramiko.SSHClient")
    def test_authentication_error_does_not_expose_password(self, ssh_client_type):
        password = "do-not-print-this"
        ssh_client_type.return_value.connect.side_effect = database_llm.paramiko.AuthenticationException()
        with self.assertRaises(database_llm.SSHConnectionError) as caught:
            database_llm.connect_ssh("ilab.cs.rutgers.edu", "ais113", password)
        self.assertNotIn(password, str(caught.exception))
        ssh_client_type.return_value.close.assert_called_once_with()


class RemoteQueryTests(unittest.TestCase):
    def test_sends_shell_quoted_select_and_returns_readable_table(self):
        sql = "SELECT 'safe value' AS label;"
        stdout = FakeStream(" label\n------------\n safe value\n(1 row)\n")
        stderr = FakeStream("")
        ssh_client = Mock()
        ssh_client.exec_command.return_value = (Mock(), stdout, stderr)

        result = database_llm.execute_remote_query(ssh_client, sql)

        self.assertEqual(result, " label\n------------\n safe value\n(1 row)")
        command = ssh_client.exec_command.call_args.args[0]
        self.assertEqual(
            command,
            '{} {}'.format(database_llm.REMOTE_RUNNER_COMMAND, database_llm.shlex.quote(sql)),
        )

    def test_surfaces_remote_query_errors(self):
        ssh_client = Mock()
        ssh_client.exec_command.return_value = (
            Mock(),
            FakeStream("", exit_code=1),
            FakeStream("ERROR: relation does not exist\n"),
        )
        with self.assertRaisesRegex(database_llm.RemoteQueryError, "relation does not exist"):
            database_llm.execute_remote_query(ssh_client, "SELECT * FROM ais113.preliminary;")

    def test_validates_query_before_opening_remote_command(self):
        ssh_client = Mock()
        with self.assertRaises(database_llm.SQLExtractionError):
            database_llm.execute_remote_query(ssh_client, "DELETE FROM ais113.preliminary;")
        ssh_client.exec_command.assert_not_called()


class InteractiveLoopTests(unittest.TestCase):
    def test_only_exact_exit_stops_and_question_errors_are_recoverable(self):
        model = Mock()
        model.create_chat_completion.side_effect = [
            {"choices": [{"message": {"content": "DELETE FROM ais113.preliminary;"}}]},
            {"choices": [{"message": {"content": "SELECT 1;"}}]},
            {"choices": [{"message": {"content": "One row was returned."}}]},
        ]
        run_query = Mock(return_value=" value\n-------\n 1\n(1 row)")
        outputs = []
        inputs = iter(["bad generated SQL", "this is not the exit command", "exit"])

        database_llm.interactive_loop(
            model,
            "schema prompt",
            run_query,
            input_fn=lambda _prompt: next(inputs),
            output_fn=outputs.append,
        )

        self.assertEqual(run_query.call_count, 1)
        self.assertTrue(any("Only a SELECT query is allowed" in text for text in outputs))
        self.assertTrue(
            any("Database results:\n value\n-------\n 1\n(1 row)" in text for text in outputs)
        )
        self.assertTrue(any("One row was returned." in text for text in outputs))
        self.assertEqual(outputs[-1], "Goodbye.")

    def test_model_failure_is_reported_and_next_question_runs(self):
        model = Mock()
        model.create_chat_completion.side_effect = [
            OSError("private backend detail"),
            {"choices": [{"message": {"content": "SELECT 1;"}}]},
            {"choices": [{"message": {"content": "One row was returned."}}]},
        ]
        run_query = Mock(return_value=" value\n-------\n 1\n(1 row)")
        outputs = []
        inputs = iter(["first question", "second question", "exit"])

        database_llm.interactive_loop(
            model,
            "schema prompt",
            run_query,
            input_fn=lambda _prompt: next(inputs),
            output_fn=outputs.append,
        )

        self.assertEqual(run_query.call_count, 1)
        self.assertTrue(any("local model failed while generating SQL" in text for text in outputs))
        self.assertFalse(any("private backend detail" in text for text in outputs))
        self.assertTrue(any("One row was returned." in text for text in outputs))

    def test_summary_failure_is_reported_and_next_question_runs(self):
        model = Mock()
        model.create_chat_completion.side_effect = [
            {"choices": [{"message": {"content": "SELECT 1;"}}]},
            RuntimeError("private summary detail"),
            {"choices": [{"message": {"content": "SELECT 1;"}}]},
            {"choices": [{"message": {"content": "One row was returned."}}]},
        ]
        run_query = Mock(return_value=" value\n-------\n 1\n(1 row)")
        outputs = []
        inputs = iter(["first question", "second question", "exit"])

        database_llm.interactive_loop(
            model,
            "schema prompt",
            run_query,
            input_fn=lambda _prompt: next(inputs),
            output_fn=outputs.append,
        )

        self.assertEqual(run_query.call_count, 2)
        self.assertTrue(any("failed while summarizing the results" in text for text in outputs))
        self.assertFalse(any("private summary detail" in text for text in outputs))
        self.assertTrue(any("One row was returned." in text for text in outputs))

    def test_exact_exit_does_not_call_model_or_database(self):
        model = Mock()
        run_query = Mock()
        outputs = []
        database_llm.interactive_loop(
            model,
            "schema prompt",
            run_query,
            input_fn=lambda _prompt: "exit",
            output_fn=outputs.append,
        )
        model.create_chat_completion.assert_not_called()
        run_query.assert_not_called()
        self.assertEqual(outputs, ["Goodbye."])


if __name__ == "__main__":
    unittest.main()
