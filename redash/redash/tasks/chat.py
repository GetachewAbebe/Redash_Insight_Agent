from redash import chat, models, settings
from redash.tasks.worker import Queue
from redash.utils import json_dumps, json_loads
from redash.worker import get_job_logger, job

logger = get_job_logger(__name__)

# Writing the query, one correction and the summary, plus time to run the queries.
CHAT_JOB_TIMEOUT = settings.CHAT_TIMEOUT * 3 + 60


@job("queries", queue_class=Queue, timeout=CHAT_JOB_TIMEOUT, ttl=300)
def answer_question(question, data_source_id, user_id, history=()):
    try:
        if data_source_id is None:
            return chat.answer_general_question(question)

        data_source = models.DataSource.query.get(data_source_id)
        user = models.User.query.get(user_id)
        answer = chat.answer_from_data(question, data_source, user, history)
        # Turn dates and decimals from the database into plain JSON values.
        return json_loads(json_dumps(answer))
    except chat.ChatError as e:
        return {"error": str(e)}
    except Exception:
        logger.exception("Chat question failed")
        return {"error": "Something went wrong while answering. Please try again."}
