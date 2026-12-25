import asyncio

from quart import Blueprint, abort, jsonify

from models.database import QUERIES, fetch_rows

data_blueprint = Blueprint("data", __name__)


@data_blueprint.route("/<name>")
async def get_data(name):
    if name not in QUERIES:
        abort(404)
    # The database driver is blocking, so keep it off the event loop.
    return jsonify(await asyncio.to_thread(fetch_rows, name))
