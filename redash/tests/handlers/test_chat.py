import os
from unittest import mock

from tests import BaseTestCase

KEY_SET = {"OPENAI_API_KEY": "test-key"}


class TestChatResource(BaseTestCase):
    def ask(self, data):
        return self.make_request("post", "/api/chat", data=data)

    @mock.patch.dict(os.environ, KEY_SET)
    @mock.patch("redash.handlers.chat.get_client")
    def test_returns_answer(self, get_client):
        create = get_client.return_value.chat.completions.create
        create.return_value.choices = [mock.Mock(message=mock.Mock(content="SELECT 1"))]

        rv = self.ask({"question": "Write a query"})

        self.assertEqual(rv.status_code, 200)
        self.assertEqual(rv.json, {"answer": "SELECT 1"})
        self.assertEqual(create.call_args[1]["messages"][-1], {"role": "user", "content": "Write a query"})

    def test_rejects_missing_question(self):
        self.assertEqual(self.ask({}).status_code, 400)
        self.assertEqual(self.ask({"question": "  "}).status_code, 400)

    def test_reports_missing_key(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("OPENAI_API_KEY", None)
            rv = self.ask({"question": "Hello"})
        self.assertEqual(rv.status_code, 503)
        self.assertIn("OPENAI_API_KEY", rv.json["message"])

    @mock.patch.dict(os.environ, KEY_SET)
    @mock.patch("redash.handlers.chat.get_client")
    def test_reports_provider_failure(self, get_client):
        get_client.return_value.chat.completions.create.side_effect = RuntimeError("secret detail")
        rv = self.ask({"question": "Hello"})
        self.assertEqual(rv.status_code, 502)
        self.assertNotIn("secret detail", rv.json["message"])
