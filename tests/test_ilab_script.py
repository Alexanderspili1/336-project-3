import sys
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tosubmit"))
import ilab_script


class PrepareReadOnlySelectTests(unittest.TestCase):
    def test_wraps_select_and_allows_trailing_comments(self):
        sql = "SELECT 1; -- final comment"
        prepared = ilab_script.prepare_read_only_select(sql)
        self.assertIn("BEGIN TRANSACTION READ ONLY;", prepared)
        self.assertIn("SELECT 1", prepared)
        self.assertTrue(prepared.endswith("COMMIT;"))

    def test_allows_semicolons_inside_quoted_values(self):
        prepared = ilab_script.prepare_read_only_select("SELECT ';' AS value")
        self.assertIn("SELECT ';' AS value", prepared)

    def test_allows_cte_select(self):
        prepared = ilab_script.prepare_read_only_select(
            "WITH values_cte AS (SELECT 1 AS value) SELECT value FROM values_cte"
        )
        self.assertIn("WITH values_cte", prepared)

    def test_rejects_non_select_and_multiple_statements(self):
        for sql in ("DELETE FROM application", "SELECT 1; DELETE FROM application"):
            with self.subTest(sql=sql):
                with self.assertRaises(ValueError):
                    ilab_script.prepare_read_only_select(sql)

    def test_rejects_unterminated_quotes_and_comments(self):
        for sql in ("SELECT 'unfinished", "SELECT 1 /* unfinished"):
            with self.subTest(sql=sql):
                with self.assertRaises(ValueError):
                    ilab_script.prepare_read_only_select(sql)


class MainTests(unittest.TestCase):
    @patch("ilab_script.subprocess.run")
    @patch("ilab_script.shutil.which", return_value="psql")
    def test_calls_psql_with_read_only_query_and_inherited_auth(self, _which, run):
        run.return_value.returncode = 0
        result = ilab_script.main(["SELECT 1"])
        self.assertEqual(result, 0)
        command = run.call_args.args[0]
        self.assertIn("-h", command)
        self.assertIn("postgres.cs.rutgers.edu", command)
        self.assertIn("-c", command)
        self.assertIn("BEGIN TRANSACTION READ ONLY;", command[-1])
        self.assertNotIn("-W", command)
        self.assertNotIn("-U", command)
        self.assertNotIn("-d", command)


if __name__ == "__main__":
    unittest.main()
