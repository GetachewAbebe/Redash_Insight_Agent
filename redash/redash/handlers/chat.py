from flask import request

from redash import models
from redash.handlers.base import BaseResource, get_object_or_404
from redash.permissions import not_view_only, require_access, require_permission
from redash.serializers import serialize_job
from redash.tasks.chat import answer_question

MAX_QUESTION_LENGTH = 2000
MAX_HISTORY_LENGTH = 10000


def is_valid_history(history):
    return (
        isinstance(history, list)
        and all(
            isinstance(item, dict) and isinstance(item.get("question"), str) and isinstance(item.get("sql"), str)
            for item in history
        )
        and sum(len(item["question"]) + len(item["sql"]) for item in history) <= MAX_HISTORY_LENGTH
    )


class ChatResource(BaseResource):
    # Return plain dicts, not jsonify(): the API layer ignores the status code of a ready-made Response.
    @require_permission("execute_query")
    def post(self):
        """
        Queue a question for the chat assistant. Poll /api/jobs/<id> for the answer.

        :<json string question: The question
        :<json number data_source_id: Data source to answer from, or null for general SQL help
        :<json array history: Earlier questions with their SQL, oldest first
        """
        body = request.get_json(silent=True)
        body = body if isinstance(body, dict) else {}

        question = body.get("question")
        if not isinstance(question, str) or not question.strip():
            return {"message": "Please enter a question."}, 400
        if len(question) > MAX_QUESTION_LENGTH:
            return {"message": "Please keep questions under {} characters.".format(MAX_QUESTION_LENGTH)}, 400

        history = body.get("history") or []
        if not is_valid_history(history):
            return {"message": "The chat history is not valid."}, 400

        data_source_id = body.get("data_source_id")
        if data_source_id is not None:
            data_source = get_object_or_404(models.DataSource.get_by_id_and_org, data_source_id, self.current_org)
            require_access(data_source, self.current_user, not_view_only)
            if data_source.paused:
                return {"message": "{} is paused. Please try later.".format(data_source.name)}, 400
            if data_source.query_runner.syntax != "sql":
                return {"message": "The chat can only query SQL data sources."}, 400

        self.record_event(
            {
                "action": "ask",
                "object_id": data_source_id,
                "object_type": "chat",
                "question": question,
            }
        )
        return serialize_job(answer_question.delay(question.strip(), data_source_id, self.current_user.id, history))
