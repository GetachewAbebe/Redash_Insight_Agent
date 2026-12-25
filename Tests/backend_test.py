import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "Backend"))
from app import app
from models.database import QUERIES


class TestDataRoutes(unittest.IsolatedAsyncioTestCase):
    async def test_returns_rows(self):
        rows = [{"City name": "Addis Ababa", "Views": 1252}]
        with mock.patch("controllers.routes.fetch_rows", return_value=rows) as fetch_rows:
            response = await app.test_client().get("/data/cities_table_data")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(await response.get_json(), rows)
        fetch_rows.assert_called_once_with("cities_table_data")

    async def test_unknown_table_is_rejected(self):
        with mock.patch("controllers.routes.fetch_rows") as fetch_rows:
            response = await app.test_client().get("/data/pg_user")
        self.assertEqual(response.status_code, 404)
        fetch_rows.assert_not_called()

    def test_every_query_uses_a_table_in_the_schema(self):
        with open(os.path.join(ROOT, "database", "db_schema.sql")) as schema:
            tables = set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", schema.read()))
        for name, query in QUERIES.items():
            with self.subTest(name):
                self.assertIn(re.search(r'FROM "(\w+)"', query).group(1), tables)


if __name__ == "__main__":
    unittest.main()
