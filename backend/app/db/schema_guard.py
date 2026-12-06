"""
Induláskori sémaellenőrzés.

A szerver indulásakor ellenőrzi, hogy az adatbázis tartalmazza-e a kód által
elvárt újabb oszlopokat, és a hiányzót pótolja. Így egy új telepítés akkor sem
áll le, ha az Alembic-migráció futtatása elmaradt. A művelet idempotens:
ha az oszlop már létezik, nem történik semmi.
"""
import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


def ensure_schema(engine: Engine) -> None:
    try:
        inspector = inspect(engine)
        if "note" not in inspector.get_table_names():
            return
        columns = {column["name"] for column in inspector.get_columns("note")}
        if "extracted_text" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE note ADD COLUMN extracted_text TEXT"))
            logger.info("A note.extracted_text oszlop létrehozva.")
    except Exception:
        logger.exception("A sémaellenőrzés nem sikerült.")
