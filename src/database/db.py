import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, event

load_dotenv()

engine = create_engine(
    os.getenv("DATABASE_URL") or "sqlite:///data/medical_rag.db"
)

if engine.dialect.name == "sqlite":

    # SQLite ignores foreign keys unless each connection turns them on
    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
