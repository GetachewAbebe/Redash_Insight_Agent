"""Read access to the YouTube tables created by NoteBooks/data_loader.ipynb."""

from functools import lru_cache

from sqlalchemy import create_engine, text

from config import config


def _all_rows(table):
    return f'SELECT * FROM "{table}"'


def _daily_total(metric):
    return f'SELECT "Date", "{metric}" FROM "totals_table_data" WHERE "{metric}" IS NOT NULL ORDER BY "Date"'


# Endpoint name -> query. Only the queries listed here can be run through the API.
QUERIES = {
    "cities_chart_data": _all_rows("cities_chart_data"),
    "cities_table_data": _all_rows("cities_table_data"),
    "total_views": _daily_total("Views"),
    "content_type_chart_data": _all_rows("content_type_chart_data"),
    "content_type_table_data": _all_rows("content_type_table_data"),
    "device_type_chart_data": _all_rows("device_type_chart_data"),
    "device_type_table_data": _all_rows("device_type_table_data"),
    "geography_chart_data": _all_rows("geography_chart_data"),
    "geography_table_data": _all_rows("geography_table_data"),
    "new_returning_viewers_chart_data": _all_rows("new_and_returning_viewers_chart_data"),
    "new_returning_viewers_table_data": _all_rows("new_and_returning_viewers_table_data"),
    "operating_system_chart_data": _all_rows("operating_system_chart_data"),
    "operating_system_table_data": _all_rows("operating_system_table_data"),
    "sharing_service_chart_data": _all_rows("sharing_service_chart_data"),
    "sharing_service_table_data": _all_rows("sharing_service_table_data"),
    "sharing_service_totals": _daily_total("Shares"),
    "subscription_source_chart_data": _all_rows("subscription_source_chart_data"),
    "subscription_source_table_data": _all_rows("subscription_source_table_data"),
    "subscription_source_totals": _daily_total("Subscribers"),
    "subscription_status_chart_data": _all_rows("subscription_status_chart_data"),
    "subscription_status_table_data": _all_rows("subscription_status_table_data"),
    "subtitles_chart_data": _all_rows("subtitles_and_cc_chart_data"),
    "subtitles_table_data": _all_rows("subtitles_and_cc_table_data"),
    "traffic_source_chart_data": _all_rows("traffic_source_chart_data"),
    "traffic_source_table_data": _all_rows("traffic_source_table_data"),
    "viewer_age_table_data": _all_rows("viewer_age_table_data"),
    "viewer_gender_table_data": _all_rows("viewer_gender_table_data"),
    "viewership_by_date_table_data": _all_rows("viewership_by_date_table_data"),
}


@lru_cache(maxsize=1)
def get_engine():
    return create_engine(config.DATABASE_URL, pool_pre_ping=True)


def fetch_rows(name):
    """Return the rows for an endpoint as a list of dictionaries."""
    with get_engine().connect() as connection:
        return [dict(row) for row in connection.execute(text(QUERIES[name])).mappings()]
