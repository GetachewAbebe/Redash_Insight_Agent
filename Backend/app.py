from quart import Quart

from config import config
from controllers.routes import data_blueprint

app = Quart(__name__)
app.config.from_object(config)
app.register_blueprint(data_blueprint, url_prefix="/data")

if __name__ == "__main__":
    app.run()
