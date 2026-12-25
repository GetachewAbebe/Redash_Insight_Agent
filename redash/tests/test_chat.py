from decimal import Decimal
from unittest import TestCase, mock

from redash import chat
from redash.query_runner.pg import PostgreSQL

SCHEMA = [{"name": "cities", "columns": [{"name": "City name", "type": "text"}, {"name": "Views", "type": "bigint"}]}]
RESULT = {
    "columns": [{"name": "City name"}, {"name": "Views"}],
    "rows": [{"City name": "Addis Ababa", "Views": 1252}],
}


class TestCheckSelectOnly(TestCase):
    def test_allows_reading(self):
        for sql in (
            "SELECT 1",
            "SELECT 1;",
            "-- top cities\nSELECT 1",
            "WITH t AS (SELECT 1 AS a) SELECT a FROM t",
            "SELECT REPLACE(name, 'a', 'b') FROM t",
            "SELECT 'DELETE; DROP TABLE t' AS note",
            'SELECT "update", "into" FROM t',
        ):
            with self.subTest(sql):
                chat.check_select_only(sql)

    def test_removes_the_semicolon(self):
        self.assertEqual(chat.check_select_only("SELECT 1 ;\n"), "SELECT 1")

    def test_rejects_everything_else(self):
        for sql in (
            "",
            "DELETE FROM t",
            "DROP TABLE t",
            "UPDATE t SET a = 1",
            "REPLACE INTO t VALUES (1)",
            "SELECT 1; DELETE FROM t",
            "SELECT 1; SELECT 2",
            "SELECT * INTO copied FROM t",
            "WITH gone AS (DELETE FROM t RETURNING *) SELECT * FROM gone",
            "WITH a AS (SELECT 1) INSERT INTO t SELECT * FROM a",
            "EXPLAIN ANALYZE DELETE FROM t",
            "COPY t TO '/tmp/t'",
            "SET ROLE postgres",
        ):
            with self.subTest(sql):
                self.assertRaises(chat.UnsafeQueryError, chat.check_select_only, sql)


class TestQuoteColumns(TestCase):
    def quote(self, sql, quote='"'):
        columns = ["City name", "Views", "Date"]
        return chat.quote_columns(sql, [{"name": "totals", "columns": columns}], quote)

    def test_quotes_bare_columns(self):
        self.assertEqual(self.quote("SELECT SUM(Views) FROM totals"), 'SELECT SUM("Views") FROM totals')
        self.assertEqual(self.quote("SELECT t.views FROM totals t"), 'SELECT t."Views" FROM totals t')
        self.assertEqual(self.quote("SELECT City_name FROM totals"), 'SELECT "City name" FROM totals')
        self.assertEqual(self.quote("SELECT Views FROM totals", "`"), "SELECT `Views` FROM totals")
        self.assertEqual(self.quote("SELECT Date::DATE FROM totals"), 'SELECT "Date"::DATE FROM totals')

    def test_repairs_quoted_columns(self):
        self.assertEqual(self.quote('SELECT "City_name" FROM totals'), 'SELECT "City name" FROM totals')

    def test_leaves_everything_else_alone(self):
        for sql in (
            'SELECT "Views" FROM totals',
            "SELECT 'Views' AS label FROM totals -- Views",
            "SELECT unknown, views(1) FROM totals",
            'SELECT CAST("Date" AS Date), "Date"::Date, Date \'2020-01-01\' FROM totals',
        ):
            with self.subTest(sql):
                self.assertEqual(self.quote(sql), sql)

    def test_skips_ambiguous_names(self):
        schema = [{"name": "t", "columns": ["a b", "a_B"]}]
        self.assertEqual(chat.quote_columns("SELECT A_b FROM t", schema, '"'), "SELECT A_b FROM t")


class TestCastDates(TestCase):
    def test_converts_columns_in_date_functions(self):
        for sql, expected in (
            ("to_char(\"Date\", 'YYYY-MM')", "to_char(\"Date\"::date, 'YYYY-MM')"),
            ("DATE_TRUNC('month', \"Date\")", "DATE_TRUNC('month', \"Date\"::timestamp)"),
            ('EXTRACT(YEAR FROM "Date")', 'EXTRACT(YEAR FROM "Date"::timestamp)'),
        ):
            with self.subTest(sql):
                self.assertEqual(chat.cast_dates(sql), expected)

    def test_leaves_everything_else_alone(self):
        for sql in (
            "to_char(\"Date\"::date, 'YYYY-MM')",
            "to_char(\"Views\", '999,999')",
            "to_char(\"At\", 'YYYY-MM-DD HH24:MI')",
            'SELECT "Date" FROM t',
        ):
            with self.subTest(sql):
                self.assertEqual(chat.cast_dates(sql), sql)


class TestExplainMissingColumns(TestCase):
    def test_points_to_the_right_table(self):
        schema = [
            {"name": "daily", "columns": ["Date", "City", "Views"]},
            {"name": "totals", "columns": ["City", "Hours"]},
            {"name": "unrelated", "columns": ["Device", "Hours"]},
        ]
        hint = chat.explain_missing_columns('SELECT "City", "Hours" FROM daily', schema)
        self.assertIn('The column "Hours" is in: totals.', hint)
        self.assertIn('daily only has these columns: "City", "Date", "Views".', hint)
        self.assertNotIn("unrelated", hint)

    def test_copes_with_unknown_tables(self):
        self.assertEqual(chat.explain_missing_columns("SELECT 1 FROM nowhere", []), "")


class TestExtractSql(TestCase):
    def test_finds_sql(self):
        for reply in ("```sql\nSELECT 1\n```", "```\nSELECT 1\n```", "Here:\n```SQL\nSELECT 1\n```\nDone", "SELECT 1"):
            with self.subTest(reply):
                self.assertEqual(chat.extract_sql(reply), "SELECT 1")

    def test_ignores_plain_text(self):
        self.assertIsNone(chat.extract_sql("These tables have no revenue data."))


class TestDescribeSchema(TestCase):
    def test_includes_types_and_comments(self):
        schema = [{"name": "t", "columns": ["a", {"name": "b c", "type": "text", "comment": "note"}]}]
        self.assertEqual(chat.describe_schema(schema), '-- note\nt("a", "b c" text)')

    def test_stops_at_the_size_limit(self):
        schema = [{"name": "t{}".format(i), "columns": ["a" * 100]} for i in range(1000)]
        self.assertLessEqual(len(chat.describe_schema(schema)), chat.MAX_SCHEMA_CHARS)


@mock.patch("redash.chat.ask_model")
class TestAnswerFromData(TestCase):
    def setUp(self):
        self.runner = PostgreSQL({"dbname": "test"})
        self.runner.run_query = mock.Mock(return_value=(RESULT, None))
        self.data_source = mock.Mock(query_runner=self.runner)
        self.data_source.get_schema.return_value = SCHEMA

    def ask(self):
        return chat.answer_from_data("Top city?", self.data_source, None)

    def test_runs_the_query_and_summarizes(self, ask_model):
        ask_model.side_effect = ['```sql\nSELECT "City name", "Views" FROM cities\n```', "Addis Ababa, with 1252."]

        answer = self.ask()

        self.assertEqual(answer["answer"], "Addis Ababa, with 1252.")
        self.assertEqual(answer["sql"], 'SELECT "City name", "Views" FROM cities')
        self.assertEqual(answer["columns"], ["City name", "Views"])
        self.assertEqual(answer["rows"], RESULT["rows"])
        self.assertIn("LIMIT 1000", self.runner.run_query.call_args[0][0])
        self.assertIn('"City name" text', ask_model.call_args_list[0][0][0][0]["content"])

    def test_includes_recent_history(self, ask_model):
        ask_model.side_effect = ["```sql\nSELECT 2\n```", "Done."]
        history = [{"question": "Question {}".format(i), "sql": "SELECT {}".format(i)} for i in range(5)]

        chat.answer_from_data("And now?", self.data_source, None, history)

        contents = [message["content"] for message in ask_model.call_args_list[0][0][0][1:]]
        self.assertEqual(len(contents), 2 * chat.MAX_HISTORY + 1)
        self.assertEqual(contents[0], "Question 2")
        self.assertEqual(contents[-1], "And now?")

    def test_history_is_only_used_for_follow_ups(self, ask_model):
        history = [{"question": "Views in 2021?", "sql": "SELECT 1"}]
        for question, uses_history in (
            ("And for 2022?", True),
            ("What about Kenya?", True),
            ("Show that per month", True),
            ("Top 5 by views: cities", False),
            ("Which country and city has the most views?", False),
        ):
            with self.subTest(question):
                ask_model.reset_mock()
                ask_model.side_effect = ["```sql\nSELECT 2\n```", "Done."]
                chat.answer_from_data(question, self.data_source, None, history)
                messages = ask_model.call_args_list[0][0][0]
                self.assertEqual(len(messages), 4 if uses_history else 2)

    def test_corrects_a_failed_query(self, ask_model):
        self.runner.run_query.side_effect = [(None, "no such column"), (RESULT, None)]
        ask_model.side_effect = ["```sql\nSELECT bad\n```", "```sql\nSELECT good\n```", "Done."]

        self.assertEqual(self.ask()["sql"], "SELECT good")
        self.assertIn("no such column", ask_model.call_args_list[1][0][0][-1]["content"])

    def test_gives_up_after_the_correction_fails(self, ask_model):
        self.runner.run_query.return_value = (None, "no such column")
        ask_model.return_value = "```sql\nSELECT bad\n```"

        with self.assertRaisesRegex(chat.ChatError, "SELECT bad"):
            self.ask()
        self.assertEqual(self.runner.run_query.call_count, chat.MAX_ATTEMPTS)

    def test_never_runs_an_unsafe_query(self, ask_model):
        ask_model.return_value = "```sql\nDELETE FROM cities\n```"
        self.assertRaises(chat.UnsafeQueryError, self.ask)
        self.runner.run_query.assert_not_called()

    def test_passes_on_a_reply_without_sql(self, ask_model):
        ask_model.return_value = "There is no revenue data."
        self.assertEqual(self.ask(), {"answer": "There is no revenue data."})
        self.runner.run_query.assert_not_called()

    def test_empty_result_is_not_sent_to_the_model(self, ask_model):
        self.runner.run_query.return_value = ({"columns": RESULT["columns"], "rows": []}, None)
        ask_model.return_value = "```sql\nSELECT 1\n```"
        self.assertIn("no rows", self.ask()["answer"])
        self.assertEqual(ask_model.call_count, 1)

    def test_keeps_the_rows_if_the_summary_fails(self, ask_model):
        ask_model.side_effect = ["```sql\nSELECT 1\n```", chat.ChatError("offline")]
        self.assertEqual(self.ask()["rows"], RESULT["rows"])


class TestUnknownNumbers(TestCase):
    source = '[{"Date": "2022-09-06", "Views": 1069, "Hours": 14.3452}]'

    def test_accepts_numbers_from_the_result(self):
        for summary in ("1069 views", "1,069 views", "14.35 hours", "14 hours", "On September 6, 2022.", "No numbers"):
            with self.subTest(summary):
                self.assertFalse(chat.has_unknown_numbers(summary, self.source))

    def test_finds_changed_numbers(self):
        for summary in ("10,690 views", "1068 views", "14.5 hours"):
            with self.subTest(summary):
                self.assertTrue(chat.has_unknown_numbers(summary, self.source))

    @mock.patch("redash.chat.ask_model", return_value="Addis Ababa has 12,520 views.")
    def test_a_wrong_summary_is_not_shown(self, _):
        self.assertEqual(chat.summarize("Top city?", RESULT), chat.PLAIN_SUMMARY)


class TestLongResults(TestCase):
    @mock.patch("redash.chat.ask_model")
    def test_are_summarized_without_the_model(self, ask_model):
        rows = [{"month": "2022-0{}".format(i), "views": Decimal(i * 1000)} for i in range(1, 8)]
        data = {"columns": [{"name": "month"}, {"name": "views"}], "rows": rows}
        self.assertEqual(
            chat.summarize("Views per month", data), "Highest views: 2022-07 (7,000). Lowest: 2022-01 (1,000)."
        )
        ask_model.assert_not_called()

    def test_without_numbers_or_labels(self):
        for row in ({"views": 1}, {"city": "a"}, {"city": "a", "views": None}):
            data = {"columns": [{"name": name} for name in row], "rows": [row] * 6}
            with self.subTest(row):
                self.assertEqual(chat.summarize("Question", data), chat.PLAIN_SUMMARY)


class TestAskModel(TestCase):
    @mock.patch("redash.chat.OpenAI")
    def test_hides_connection_details(self, client):
        client.return_value.chat.completions.create.side_effect = RuntimeError("secret detail")
        with self.assertRaises(chat.ChatError) as raised:
            chat.ask_model([])
        self.assertNotIn("secret detail", str(raised.exception))
