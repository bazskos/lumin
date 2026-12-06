"""Note extracted_text column (PDF text)

Revision ID: a41d9e7b2f10
Revises: 8f2a4c1b7c3d
Create Date: 2026-12-06 20:30:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "a41d9e7b2f10"
down_revision: Union[str, None] = "8f2a4c1b7c3d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column() -> bool:
    inspector = sa.inspect(op.get_bind())
    return "extracted_text" in {column["name"] for column in inspector.get_columns("note")}


def upgrade() -> None:
    # A feltöltött PDF-ből kinyert szöveg. Idempotens: az induláskori
    # sémaellenőrzés (app/db/schema_guard.py) már létrehozhatta az oszlopot.
    if not _has_column():
        op.add_column("note", sa.Column("extracted_text", sa.Text(), nullable=True))


def downgrade() -> None:
    if _has_column():
        with op.batch_alter_table("note") as batch_op:
            batch_op.drop_column("extracted_text")
