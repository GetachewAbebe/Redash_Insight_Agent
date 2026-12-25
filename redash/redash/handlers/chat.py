import logging
import os
from functools import lru_cache

from flask import request
from openai import OpenAI

from redash.handlers.base import BaseResource

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a redash visualization assistant, skilled in SQL queries and data visualization. "
    "You are only required to give answers for query and data visualization questions. "
    "If asked about a topic outside these two, make sure to respond that you have no information "
    "regarding that question. I am only here to help you with your query and data visualization questions. "
    "When asked to write queries, only provide the code without descriptions."
)


@lru_cache(maxsize=1)
def get_client():
    # Created on first use so that Redash can start without an OpenAI key.
    return OpenAI(api_key=os.environ["OPENAI_API_KEY"])


class ChatResource(BaseResource):
    # Return plain dicts, not jsonify(): the API layer ignores the status code of a ready-made Response.
    def post(self):
        body = request.get_json(silent=True)
        question = body.get("question") if isinstance(body, dict) else None
        if not isinstance(question, str) or not question.strip():
            return {"message": "Please enter a question."}, 400

        if not os.environ.get("OPENAI_API_KEY"):
            return {"message": "The chat assistant is not configured: OPENAI_API_KEY is not set."}, 503

        try:
            completion = get_client().chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": question},
                ],
            )
        except Exception:
            logger.exception("Chat completion failed")
            return {"message": "The chat assistant could not answer. Please try again."}, 502

        return {"answer": completion.choices[0].message.content}
