"""Turns questions into SQL with a language model, runs the SQL and explains the result."""

import logging
import re
from decimal import Decimal

import sqlparse
from openai import OpenAI
from sqlparse import tokens as T

from redash import settings
from redash.utils import json_dumps

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2
MAX_SCHEMA_CHARS = 12000
# Longer results are summarized in code, which is faster and never gets a number wrong.
MAX_ROWS_FOR_MODEL_SUMMARY = 5
MAX_HISTORY = 3

# Databases that support the to_char example below.
POSTGRES_DATABASES = ("pg", "redshift", "redshift_iam", "cockroach")

BACKTICK_DATABASES = ("mysql", "rds_mysql", "bigquery", "hive", "databricks")

GENERAL_PROMPT = (
    "You are a Redash assistant who helps with SQL queries and data visualization. "
    "Politely decline questions about anything else. Put SQL in a ```sql code block."
)

SQL_PROMPT = """You write {syntax} queries that answer questions about a database.

Rules:
- Reply with exactly one SELECT statement in a ```sql code block and nothing else.
- Use only the tables and columns listed below. Never invent names.
- Copy table and column names exactly, and always quote column names like {quote}this{quote}.
- When asked for the top or most of something, sort in descending order and use LIMIT.
- Whenever you select numbers per group, also select the column that names the group.
- When asked to compare, return every group. Do not use LIMIT.
- When asked for several numbers, return each one in its own column.
- If the question cannot be answered from these tables, reply with one short sentence and no code block.

Examples, for a different database:
Which shop sold the most?
SELECT {quote}Shop name{quote}, {quote}Sales{quote} FROM shop_totals ORDER BY {quote}Sales{quote} DESC LIMIT 1
How many sales were there in March 2023?
SELECT SUM({quote}Sales{quote}) AS sales FROM shop_daily WHERE {quote}Day{quote} >= '2023-03-01' AND {quote}Day{quote} < '2023-04-01'
How many items were added and removed?
SELECT SUM({quote}Added{quote}) AS added, SUM({quote}Removed{quote}) AS removed FROM stock
{month_example}

Tables:
{schema}"""

MONTH_EXAMPLE = """
Show sales per month
SELECT to_char("Day"::date, 'YYYY-MM') AS month, SUM("Sales") AS sales FROM shop_daily GROUP BY 1 ORDER BY 1"""

PLAIN_SUMMARY = "Here are the results."

CORRECTION_PROMPT = """That query failed: {error}
{hints}
Reply with a corrected query in a ```sql code block."""

SUMMARY_PROMPT = (
    "Answer the user's question in one or two short sentences, using only the query result provided. "
    "Copy numbers exactly as they appear. Do not mention SQL, and do not guess at causes."
)


FOLLOW_UP = re.compile(
    r"^\s*(and|but|or|now|also|then|only|just|same|what about|how about)\b|\b(that|those|these|them|it|same|instead)\b",
    re.IGNORECASE,
)


class ChatError(Exception):
    """An error with a message that is safe to show to the user."""


class UnsafeQueryError(ChatError):
    pass


def ask_model(messages):
    client = OpenAI(
        base_url=settings.CHAT_BASE_URL,
        # The client insists on a key, although Ollama ignores it.
        api_key=settings.CHAT_API_KEY or "not-needed",
        timeout=settings.CHAT_TIMEOUT,
        max_retries=0,
    )
    try:
        completion = client.chat.completions.create(model=settings.CHAT_MODEL, messages=messages, temperature=0)
    except Exception as e:
        logger.exception("Chat model request failed")
        raise ChatError("The chat model is not available. Check that it is running and try again.") from e
    return (completion.choices[0].message.content or "").strip()


def describe_schema(schema, quote='"'):
    """Describe tables compactly, for example: cities("City name" text, "Views" bigint) -- column notes"""
    lines = []
    length = 0
    for table in schema:
        columns = []
        notes = []
        for column in table["columns"]:
            if not isinstance(column, dict):
                column = {"name": column}
            description = quote + column["name"] + quote
            if column.get("type"):
                description += " " + column["type"]
            if column.get("comment"):
                notes.append(column["comment"])
            columns.append(description)
        line = "{}({})".format(table["name"], ", ".join(columns))
        if notes:
            line = "-- {}\n{}".format("; ".join(notes), line)
        length += len(line) + 1
        if length > MAX_SCHEMA_CHARS:
            logger.warning("Chat prompt includes only %d of %d tables", len(lines), len(schema))
            break
        lines.append(line)
    return "\n".join(lines)


def extract_sql(reply):
    match = re.search(r"```(?:\w*[ \t]*\r?\n)?(.*?)```", reply, re.DOTALL)
    if match:
        return match.group(1).strip()
    if re.match(r"(select|with)\b", reply, re.IGNORECASE):
        return reply
    return None


def check_select_only(sql):
    """Return the statement without its semicolon, or raise if it is not a single plain SELECT.

    This is a second line of defence. The data source should also use a read-only database user.
    """
    statements = [s for s in sqlparse.parse(sql) if s.token_first(skip_cm=True) and str(s).strip(" \r\n\t;")]
    if len(statements) != 1:
        raise UnsafeQueryError("Only a single SELECT query can be run from the chat.")

    statement = statements[0]
    if statement.get_type() != "SELECT":
        raise UnsafeQueryError("Only SELECT queries can be run from the chat.")

    for token in statement.flatten():
        keyword = token.normalized.upper()
        # REPLACE is also a common text function, and cannot start a statement that got this far.
        changes_data = token.ttype in (T.Keyword.DML, T.Keyword.DDL) and keyword not in ("SELECT", "REPLACE")
        if changes_data or (token.ttype in T.Keyword and keyword == "INTO"):
            raise UnsafeQueryError("Only queries that read data can be run from the chat.")

    return str(statement).strip().rstrip(";").strip()


def identifier_quote(query_runner):
    return "`" if query_runner.type() in BACKTICK_DATABASES else '"'


def quote_columns(sql, schema, quote):
    """Repair column names that the model left bare or wrote slightly wrong, as in SUM(Views) or Subscribers_gained.

    Small models often forget the quotes, and databases such as PostgreSQL then look for a lowercase name.
    """

    def normalize(name):
        return name.lower().replace("_", " ")

    names = {}
    for table in schema:
        for column in table["columns"]:
            name = column["name"] if isinstance(column, dict) else column
            names.setdefault(normalize(name), set()).add(name)

    tokens = list(sqlparse.parse(sql)[0].flatten())
    visible = [i for i, token in enumerate(tokens) if not token.is_whitespace]
    parts = [token.value for token in tokens]
    for position, index in enumerate(visible):
        token = tokens[index]
        before = tokens[visible[position - 1]].value.upper() if position else ""
        after = tokens[visible[position + 1]] if position + 1 < len(visible) else None
        if after is not None and after.value == "(":
            continue

        if token.ttype is T.Name and not token.value.startswith(('"', "`", "[")):
            name = token.value
        elif token.ttype is T.Literal.String.Symbol or token.ttype is T.Name:
            name = token.value[1:-1]
        elif token.value.istitle() and token.value in names.get(normalize(token.value), set()):
            # The parser takes some capitalized columns, such as Views and Date, for keywords or types.
            is_type = before in ("::", "AS") or (after is not None and after.ttype is T.Literal.String.Single)
            if is_type or not (token.ttype in T.Keyword or token.ttype is T.Name.Builtin):
                continue
            name = token.value
        else:
            continue

        matches = names.get(normalize(name), set())
        if name in matches:
            parts[index] = quote + name + quote
        elif len(matches) == 1:
            parts[index] = quote + next(iter(matches)) + quote
    return "".join(parts)


def cast_dates(sql):
    """Convert columns to dates where PostgreSQL date functions need it, as dates are often stored as text."""
    sql = re.sub(r"""\b(to_char\(\s*)("[^"]+")(\s*,\s*'[^'H]*(?:YY|MM|DD)[^'H]*')""", r"\1\2::date\3", sql, flags=re.I)
    sql = re.sub(r"""\b(date_trunc\(\s*'\w+'\s*,\s*)("[^"]+")(\s*\))""", r"\1\2::timestamp\3", sql, flags=re.I)
    return re.sub(r"""\b(extract\(\s*\w+\s+from\s+)("[^"]+")(\s*\))""", r"\1\2::timestamp\3", sql, flags=re.I)


def explain_missing_columns(sql, schema):
    """Say which tables have the columns that a failed query looked for in the wrong table."""
    identifiers = {token.value.strip('"`[]') for token in sqlparse.parse(sql)[0].flatten()}
    tables = {
        table["name"]: {column["name"] if isinstance(column, dict) else column for column in table["columns"]}
        for table in schema
    }
    used = [name for name in tables if name in identifiers]
    available = set().union(*(tables[name] for name in used))
    # Only suggest tables that share a column with the ones used, so that the hint stays short.
    hints = []
    for column in sorted(set().union(*tables.values()) & identifiers - available):
        owners = [name for name, columns in tables.items() if column in columns and columns & available & identifiers]
        if owners:
            hints.append('The column "{}" is in: {}.'.format(column, ", ".join(owners[:5])))
    hints += ['{} only has these columns: "{}".'.format(name, '", "'.join(sorted(tables[name]))) for name in used]
    return "\n".join(hints)


def find_numbers(text):
    return [number.replace(",", "") for number in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)]


def has_unknown_numbers(summary, source):
    """Check whether a summary has a number that is neither in the source nor a rounded number from it."""
    known = [float(number) for number in find_numbers(source)]
    for number in find_numbers(summary):
        decimals = len(number.partition(".")[2])
        if not any(abs(float(number) - value) <= 0.5 * 10**-decimals + 1e-9 for value in known):
            return True
    return False


def format_number(value):
    return "{:,.2f}".format(value).rstrip("0").rstrip(".")


def describe_extremes(data):
    """Name the highest and lowest rows, for example: Highest views: 2022-08 (2,835). Lowest: 2021-02 (3)."""
    rows = data["rows"]
    names = [column["name"] for column in data["columns"]]
    numbers = [name for name in names if all(isinstance(row[name], (int, float, Decimal)) for row in rows)]
    labels = [name for name in names if name not in numbers]
    if not labels or not numbers:
        return PLAIN_SUMMARY

    value = numbers[0]

    def describe(row):
        return "{} ({})".format(", ".join(str(row[label]) for label in labels), format_number(row[value]))

    ordered = sorted(rows, key=lambda row: row[value])
    return "Highest {}: {}. Lowest: {}.".format(value, describe(ordered[-1]), describe(ordered[0]))


def summarize(question, data):
    rows = data["rows"]
    if not rows:
        return "The query ran, but it returned no rows."

    if len(rows) > MAX_ROWS_FOR_MODEL_SUMMARY:
        return describe_extremes(data)

    result = json_dumps(rows)
    try:
        summary = ask_model(
            [
                {"role": "system", "content": SUMMARY_PROMPT},
                {"role": "user", "content": "Question: {}\n\nQuery result:\n{}".format(question, result)},
            ]
        )
    except ChatError:
        # The rows are still useful without a summary.
        return PLAIN_SUMMARY

    # Small models sometimes miscopy numbers. Showing only the rows is better than a wrong answer.
    if has_unknown_numbers(summary, "{} {} {}".format(question, result, len(rows))):
        logger.warning("Discarded a chat summary with numbers that are not in the result")
        return PLAIN_SUMMARY
    return summary


def answer_general_question(question):
    return {"answer": ask_model([{"role": "system", "content": GENERAL_PROMPT}, {"role": "user", "content": question}])}


def answer_from_data(question, data_source, user, history=()):
    """Answer a question. History has earlier {"question", "sql"} pairs, for follow-up questions."""
    query_runner = data_source.query_runner
    schema = data_source.get_schema()
    quote = identifier_quote(query_runner)
    prompt = SQL_PROMPT.format(
        syntax=query_runner.name(),
        schema=describe_schema(schema, quote),
        quote=quote,
        month_example=MONTH_EXAMPLE if query_runner.type() in POSTGRES_DATABASES else "",
    )
    messages = [{"role": "system", "content": prompt}]
    # Small models copy filters from earlier questions, so leave those out unless the question refers back.
    recent = list(history)[-MAX_HISTORY:] if FOLLOW_UP.search(question) else []
    for earlier in recent:
        messages += [
            {"role": "user", "content": earlier["question"]},
            {"role": "assistant", "content": "```sql\n{}\n```".format(earlier["sql"])},
        ]
    messages.append({"role": "user", "content": question})

    for _ in range(MAX_ATTEMPTS):
        reply = ask_model(messages)
        sql = extract_sql(reply)
        if sql is None:
            return {"answer": reply}

        sql = quote_columns(check_select_only(sql), schema, quote)
        if query_runner.type() in POSTGRES_DATABASES:
            sql = cast_dates(sql)
        limited_sql = query_runner.apply_auto_limit(sql, True)
        data, error = query_runner.run_query(query_runner.annotate_query(limited_sql, {"Source": "chat"}), user)
        if data is not None:
            return {
                "answer": summarize(question, data),
                "sql": sql,
                "columns": [column["name"] for column in data["columns"]],
                "rows": data["rows"],
                "row_count": len(data["rows"]),
            }

        logger.info("Chat query failed: %s", error)
        hints = explain_missing_columns(sql, schema)
        messages += [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": CORRECTION_PROMPT.format(error=error, hints=hints)},
        ]

    raise ChatError("I could not write a working query for that question. Try rephrasing it.\n```sql\n" + sql + "\n```")
