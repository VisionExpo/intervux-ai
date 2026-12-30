"""Tie recruiter invitations to candidate accounts and their direct interviews.

* candidates.candidate_profile_id: the account that accepted the invitation.
* mock_interviews.invitation_id: the invitation a live interview was taken for.
  NULL means a practice mock, which only the candidate may see.

Both stay NULL for existing rows. Which account belongs to which older invitation
was never recorded, and every interview taken so far was a practice mock.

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

# (table, column, type, referenced column)
LINKS = (
    ("candidates", "candidate_profile_id", sa.Integer, "candidate_profiles.id"),
    ("mock_interviews", "invitation_id", sa.String, "candidates.id"),
)


def upgrade() -> None:
    # Databases built with create_all and then stamped may already have these.
    inspector = sa.inspect(op.get_bind())
    for table, column, column_type, target in LINKS:
        if column not in {item["name"] for item in inspector.get_columns(table)}:
            op.add_column(
                table, sa.Column(column, column_type(), sa.ForeignKey(target), nullable=True)
            )
        index = f"ix_{table}_{column}"
        if index not in {item["name"] for item in inspector.get_indexes(table)}:
            op.create_index(index, table, [column])


def downgrade() -> None:
    for table, column, _type, _target in reversed(LINKS):
        op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_column(table, column)
