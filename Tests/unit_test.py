import contextlib
import io
import os
import sys
import unittest
from unittest import mock

import pandas as pd
import psycopg2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Scripts"))
from utils import add_missing_days, create_table_query, describe_table_query, drop_total_rows, merge_totals, read_export, run_sql_query

CONNECTION_PARAMS = {"dbname": "test_db", "user": "test_user", "host": "test_host"}


class TestRunSQLQuery(unittest.TestCase):
    def run_query(self, query):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            run_sql_query(CONNECTION_PARAMS, query)
        return output.getvalue()

    @mock.patch("utils.psycopg2.connect")
    def test_success(self, connect):
        self.assertIn("Log success", self.run_query("SELECT 1"))

        connect.assert_called_once_with(**CONNECTION_PARAMS)
        connection = connect.return_value
        connection.cursor.return_value.execute.assert_called_once_with("SELECT 1")
        connection.commit.assert_called_once_with()
        connection.close.assert_called_once_with()

    @mock.patch("utils.psycopg2.connect")
    def test_query_error_is_logged(self, connect):
        connection = connect.return_value
        connection.cursor.return_value.execute.side_effect = psycopg2.ProgrammingError("bad SQL")

        self.assertIn("Log the error:  bad SQL", self.run_query("INVALID"))
        connection.commit.assert_not_called()
        connection.close.assert_called_once_with()

    @mock.patch("utils.psycopg2.connect", side_effect=psycopg2.OperationalError("no server"))
    def test_connection_error_is_logged(self, connect):
        self.assertIn("no server", self.run_query("SELECT 1"))


class TestDataPreparation(unittest.TestCase):
    def test_export_keeps_namibia_and_fills_only_numbers(self):
        df = read_export(io.StringIO("Geography,Name,Views\nNA,,\nET,Ethiopia,5\n"))
        self.assertEqual(df["Geography"].tolist(), ["NA", "ET"])
        self.assertTrue(pd.isna(df["Name"][0]))
        self.assertEqual(df["Views"].tolist(), [0, 5])

    def test_total_row_is_dropped(self):
        df = pd.DataFrame({"Cities": ["Total", "a", None, "Showing top 500 results"], "Views": [30, 20, 10, 0]})
        self.assertEqual(drop_total_rows(df)["Views"].tolist(), [20, 10])

    def test_totals_are_merged_by_date(self):
        views = pd.DataFrame({"Date": ["2020-01-01", "2020-01-02"], "Views": [1, 2]})
        shares = pd.DataFrame({"Date": ["2020-01-01", "2020-01-02"], "Shares": [3, 4]})
        merged = merge_totals(pd.concat([views, views, shares], ignore_index=True))
        self.assertEqual(merged["Date"].tolist(), ["2020-01-01", "2020-01-02"])
        self.assertEqual(merged["Views"].tolist(), [1, 2])
        self.assertEqual(merged["Shares"].tolist(), [3, 4])

    def test_missing_days_are_added(self):
        table = pd.DataFrame({"Date": ["2020-01-03"], "Views": [3], "Watch time (hours)": [0.5]})
        totals = pd.DataFrame({"Date": ["2020-01-02", "2020-01-03"], "Views": [2, 3], "Shares": [0, 1]})
        complete = add_missing_days(table, totals)
        self.assertEqual(complete["Date"].tolist(), ["2020-01-02", "2020-01-03"])
        self.assertEqual(complete["Views"].tolist(), [2, 3])
        self.assertTrue(pd.isna(complete["Watch time (hours)"][0]))
        self.assertEqual(list(complete.columns), list(table.columns))

    def test_tables_are_described(self):
        df = pd.DataFrame({"Date": ["2020-01-01"], "Cities": ["a"], "Views": [1]})
        self.assertIn("use cities_table_data", describe_table_query(df, "cities_chart_data"))
        self.assertIn("TOTALS for each cities", describe_table_query(df.drop(columns="Date"), "cities_table_data"))

    def test_chart_tables_use_a_composite_key(self):
        df = pd.DataFrame({"Date": ["2020-01-01"], "Cities": ["a"], "Views": [1]})
        self.assertIn('PRIMARY KEY ("Date", "Cities")', create_table_query(df, "cities_chart_data"))


if __name__ == "__main__":
    unittest.main()
