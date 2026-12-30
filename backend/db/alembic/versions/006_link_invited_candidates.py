"""Link a recruiter's candidate to the account that accepted the invitation.

``candidates`` (recruiter side) and ``candidate_profiles`` (the candidate's own
account) had no relationship, so a finished mock interview could not be shown to
the recruiter who asked for it.

The column stays NULL for existing rows: which account belongs to which
invitation was never recorded, and email addresses are not verified, so there is
no safe backfill.

Revision ID: 006
Revises: 005
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMN = "candidate_profile_id"
INDEX = "ix_candidates_candidate_profile_id"


def upgrade() -> None:
    # Databases built with create_all and then stamped may already have both.
    inspector = sa.inspect(op.get_bind())
    if COLUMN not in {column["name"] for column in inspector.get_columns("candidates")}:
        op.add_column(
            "candidates",
            sa.Column(COLUMN, sa.Integer(), sa.ForeignKey("candidate_profiles.id"), nullable=True),
        )
    if INDEX not in {index["name"] for index in inspector.get_indexes("candidates")}:
        op.create_index(INDEX, "candidates", [COLUMN])


def downgrade() -> None:
    op.drop_index(INDEX, table_name="candidates")
    op.drop_column("candidates", COLUMN)
