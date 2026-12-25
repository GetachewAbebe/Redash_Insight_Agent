import datetime
from decimal import Decimal
from unittest import mock

from redash.chat import ChatError
from redash.tasks.chat import answer_question
from tests import BaseTestCase


class TestAnswerQuestion(BaseTestCase):
    def answer(self):
        return answer_question("Top city?", self.factory.data_source.id, self.factory.user.id)

    @mock.patch("redash.chat.answer_from_data")
    def test_returns_plain_values(self, answer_from_data):
        answer_from_data.return_value = {"rows": [{"day": datetime.date(2020, 1, 2), "views": Decimal("1.5")}]}
        self.assertEqual(self.answer(), {"rows": [{"day": "2020-01-02", "views": 1.5}]})
        self.assertEqual(answer_from_data.call_args[0][1:], (self.factory.data_source, self.factory.user, ()))

    @mock.patch("redash.chat.answer_from_data", side_effect=ChatError("Try again."))
    def test_reports_chat_errors(self, _):
        self.assertEqual(self.answer(), {"error": "Try again."})

    @mock.patch("redash.chat.answer_from_data", side_effect=RuntimeError("secret detail"))
    def test_hides_unexpected_errors(self, _):
        self.assertNotIn("secret detail", self.answer()["error"])

    @mock.patch("redash.chat.answer_general_question", return_value={"answer": "Hi"})
    def test_works_without_a_data_source(self, _):
        self.assertEqual(answer_question("Hello", None, self.factory.user.id), {"answer": "Hi"})
