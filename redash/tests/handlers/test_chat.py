from unittest import mock

from tests import BaseTestCase


@mock.patch("redash.handlers.chat.serialize_job", return_value={"job": {"id": "1"}})
@mock.patch("redash.handlers.chat.answer_question.delay")
class TestChatResource(BaseTestCase):
    def ask(self, **data):
        return self.make_request("post", "/api/chat", data=data)

    def test_queues_a_question(self, delay, _):
        data_source = self.factory.data_source
        rv = self.ask(question=" Top city? ", data_source_id=data_source.id)
        self.assertEqual(rv.status_code, 200)
        self.assertEqual(rv.json, {"job": {"id": "1"}})
        delay.assert_called_once_with("Top city?", data_source.id, self.factory.user.id, [])

    def test_data_source_is_optional(self, delay, _):
        self.assertEqual(self.ask(question="Hello").status_code, 200)
        delay.assert_called_once_with("Hello", None, self.factory.user.id, [])

    def test_passes_on_the_history(self, delay, _):
        history = [{"question": "Top city?", "sql": "SELECT 1"}]
        self.assertEqual(self.ask(question="And the next?", history=history).status_code, 200)
        self.assertEqual(delay.call_args[0][3], history)

    def test_rejects_bad_history(self, delay, _):
        for history in ("text", [1], [{"question": "Hi"}], [{"question": "Hi", "sql": "a" * 10001}]):
            with self.subTest(str(history)[:20]):
                self.assertEqual(self.ask(question="Hi", history=history).status_code, 400)
        delay.assert_not_called()

    def test_rejects_bad_questions(self, delay, _):
        for question in (None, "  ", 5, "a" * 2001):
            with self.subTest(str(question)[:10]):
                self.assertEqual(self.ask(question=question).status_code, 400)
        delay.assert_not_called()

    def test_requires_access_to_the_data_source(self, delay, _):
        no_access = self.factory.create_data_source()
        view_only = self.factory.create_data_source(group=self.factory.create_group(), view_only=True)
        for data_source in (no_access, view_only):
            self.assertEqual(self.ask(question="Hi", data_source_id=data_source.id).status_code, 403)
        delay.assert_not_called()

    def test_rejects_data_sources_of_another_organization(self, delay, _):
        other = self.factory.create_data_source(org=self.factory.create_org())
        self.assertEqual(self.ask(question="Hi", data_source_id=other.id).status_code, 404)
        delay.assert_not_called()

    def test_requires_permission_to_run_queries(self, delay, _):
        self.factory.default_group.permissions = ["list_dashboards"]
        self.assertEqual(self.ask(question="Hi").status_code, 403)
        delay.assert_not_called()

    def test_rejects_paused_data_sources(self, delay, _):
        self.factory.data_source.pause("Maintenance")
        rv = self.ask(question="Hi", data_source_id=self.factory.data_source.id)
        self.assertEqual(rv.status_code, 400)
        self.assertIn("paused", rv.json["message"])
        delay.assert_not_called()
