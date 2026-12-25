import os

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()


class Config:
    DEBUG = os.getenv("QUART_DEBUG", "false").lower() == "true"

    # Uses the same POSTGRES_* variables as the notebooks.
    DATABASE_URL = URL.create(
        "postgresql+psycopg2",
        username=os.getenv("POSTGRES_USERNAME", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DATABASE", "postgres"),
    )


config = Config()
