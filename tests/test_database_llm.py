import sys
import unittest
from pathlib import Path
from unittest.mock import Mock


SUBMISSION_DIR = Path(__file__).resolve().parents[1] / "tosubmit"
sys.path.insert(0, str(SUBMISSION_DIR))
import database_llm


class SQLPromptTests(unittest.TestCase):
    def test_prompt_file_contains_schema_examples_and_read_only_instructions(self):
        prompt = database_llm.load_schema_prompt()
        self.assertIn("CREATE TABLE ais113.preliminary", prompt)
        self.assertEqual(prompt.count("INSERT INTO ais113.preliminary"), 2)
        self.assertIn("Illustrative sample rows only", prompt)
        self.assertIn("Never execute or generate them", prompt)
        self.assertIn("exactly one SQL SELECT", prompt)
        self.assertIn("ais113.preliminary", prompt)
        self.assertIn("county_name text", prompt)
        self.assertIn("applicant_race_name_1 text", prompt)
        self.assertIn("loan_amount_000s IS NOT NULL", prompt)
        self.assertIn("denial_reason_3 IS NOT NULL", prompt)

    def test_build_sql_messages_include_schema_and_question(self):
        messages = database_llm.build_sql_messages("schema excerpt", "Count applications.")
        self.assertIn("schema excerpt", messages[0]["content"])
        self.assertIn("Count applications.", messages[1]["content"])

    def test_build_sql_messages_rejects_empty_question(self):
        with self.assertRaises(ValueError):
            database_llm.build_sql_messages("schema", "  ")


class SQLExtractionTests(unittest.TestCase):
    def test_extracts_plain_query_and_preserves_original_response_separately(self):
        response = "  SELECT COUNT(*) FROM ais113.preliminary;  "
        self.assertEqual(database_llm.extract_select_query(response), response.strip())

    def test_extracts_a_single_sql_fence(self):
        response = "```sql\nSELECT 1;\n```"
        self.assertEqual(database_llm.extract_select_query(response), "SELECT 1;")

    def test_extracts_inline_sql_fence(self):
        response = "```sql SELECT 1;```"
        self.assertEqual(database_llm.extract_select_query(response), "SELECT 1;")

    def test_extracts_sql_with_prose_around_it(self):
        response = (
            "Here is the query you requested:\n"
            "SELECT COUNT(*) FROM ais113.preliminary;\n"
            "This counts all applications."
        )
        self.assertEqual(
            database_llm.extract_select_query(response),
            "SELECT COUNT(*) FROM ais113.preliminary;",
        )

    def test_extracts_a_fence_surrounded_by_explanation(self):
        response = "Query:\n```sql\nSELECT 1;\n```\nThis returns one row."
        self.assertEqual(database_llm.extract_select_query(response), "SELECT 1;")

    def test_accepts_cte_and_trailing_comment(self):
        response = "WITH totals AS (SELECT 1 AS n) SELECT n FROM totals; -- done"
        self.assertEqual(database_llm.extract_select_query(response), response)

    def test_qualifies_unqualified_application_table(self):
        response = "SELECT COUNT(*) FROM preliminary;"
        self.assertIn("FROM ais113.preliminary", database_llm.extract_select_query(response))

    def test_rejects_empty_prose_non_select_and_multiple_statements(self):
        invalid = (
            "",
            "Here is the query you requested.",
            "UPDATE ais113.preliminary SET action_taken = 1",
            "SELECT 1; SELECT 2;",
            "SELECT * FROM another_table",
            "WITH changed AS (DELETE FROM ais113.preliminary RETURNING *) SELECT * FROM changed",
            "WITH values_cte AS (SELECT 1) INSERT INTO ais113.preliminary (sequence_number) SELECT * FROM values_cte",
            "```sql\nSELECT 1;\n```\n```sql\nSELECT 2;\n```",
        )
        for response in invalid:
            with self.subTest(response=response):
                with self.assertRaises(database_llm.SQLExtractionError):
                    database_llm.extract_select_query(response)

    def test_rejects_sql_with_an_extra_statement_after_surrounding_prose(self):
        response = "Query:\nSELECT 1;\nDELETE FROM ais113.preliminary;"
        with self.assertRaises(database_llm.SQLExtractionError):
            database_llm.extract_select_query(response)

    def test_rejects_incomplete_multiline_queries_without_dropping_clauses(self):
        responses = (
            "SELECT COUNT(*) FROM ais113.preliminary\nWHERE action_taken =",
            "SELECT * FROM ais113.preliminary\nWHERE loan_amount_000s >;",
            "WITH x AS (SELECT * FROM ais113.preliminary) SELECT * FROM x\nWHERE sequence_number =",
            "SELECT * FROM ais113.preliminary;\nWHERE action_taken = 3",
        )
        for response in responses:
            with self.subTest(response=response):
                with self.assertRaises(database_llm.SQLExtractionError):
                    database_llm.extract_select_query(response)

    def test_preserves_complete_multiline_query(self):
        response = "SELECT * FROM ais113.preliminary\nWHERE action_taken = 3"
        self.assertEqual(database_llm.extract_select_query(response), response)

    def test_extraction_error_retains_raw_response_for_debugging(self):
        response = "I cannot produce a query."
        with self.assertRaises(database_llm.SQLExtractionError) as caught:
            database_llm.extract_select_query(response)
        self.assertEqual(caught.exception.raw_response, response)


class ResultsPromptTests(unittest.TestCase):
    def test_results_prompt_contains_question_sql_and_actual_results(self):
        prompt = database_llm.build_results_prompt("How many?", "SELECT 4;", "total\n-----\n4")
        self.assertIn("How many?", prompt)
        self.assertIn("SELECT 4;", prompt)
        self.assertIn("total\n-----\n4", prompt)
        self.assertIn("using only the database results", prompt)
        self.assertIn("Do not return only a bare number", prompt)

    def test_results_prompt_requires_all_inputs(self):
        for values in (
            ("", "SELECT 1", "1"),
            ("Question", "", "1"),
            ("Question", "SELECT 1", ""),
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    database_llm.build_results_prompt(*values)

    def test_summary_rows_and_text_are_bounded(self):
        rows = [[str(index)] for index in range(database_llm.MAX_SUMMARY_ROWS + 1)]
        summary = database_llm.summarize_result_rows(["value"], rows)
        self.assertIn("first 100 of 101 result rows", summary)
        self.assertNotIn("| 100 |", summary)
        self.assertIn("| 99    |", summary)

        results = "row\n" * (database_llm.MAX_SUMMARY_RESULT_CHARS + 1)
        prompt = database_llm.build_results_prompt("Question", "SELECT 1;", results)
        self.assertIn("Summary input truncated", prompt)
        self.assertLessEqual(
            len(prompt.split("Database results:\n", 1)[1].split("\n\nAnswer:", 1)[0]),
            database_llm.MAX_SUMMARY_RESULT_CHARS + 100,
        )

    def test_generate_sql_preserves_raw_response_and_returns_validated_sql(self):
        raw_response = "```sql\nSELECT 1;\n```"
        model = Mock()
        model.create_chat_completion.return_value = {
            "choices": [{"message": {"content": raw_response}}]
        }
        returned_raw, sql = database_llm.generate_sql(model, "schema", "Give me one.")
        self.assertEqual(returned_raw, raw_response)
        self.assertEqual(sql, "SELECT 1;")

    def test_generate_answer_supplies_results_and_returns_model_text(self):
        model = Mock()
        model.create_chat_completion.return_value = {
            "choices": [{"message": {"content": "There is one row."}}]
        }
        answer = database_llm.generate_answer(model, "How many?", "SELECT 1;", "count\n1")
        self.assertEqual(answer, "There is one row.")
        messages = model.create_chat_completion.call_args.kwargs["messages"]
        self.assertIn("count\n1", messages[1]["content"])


if __name__ == "__main__":
    unittest.main()
