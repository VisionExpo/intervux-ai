"""Let recruiters find candidates, invite them to apply, and message them.

* candidate_profiles.visible_to_recruiters: false for everyone until they turn it on.
* job_invites: a recruiter asked this candidate to apply to this job.
* conversations and messages: recruiter and candidate, after an interview.

Revision ID: 009
Revises: 008
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Databases built with create_all and then stamped may already have these.
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("candidate_profiles")}
    if "visible_to_recruiters" not in columns:
        op.add_column(
            "candidate_profiles",
            sa.Column(
                "visible_to_recruiters", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
        )
    if not inspector.has_table("job_invites"):
        op.create_table(
            "job_invites",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column(
                "job_post_id",
                sa.String(),
                sa.ForeignKey("job_posts.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "candidate_profile_id",
                sa.Integer(),
                sa.ForeignKey("candidate_profiles.id"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint(
                "job_post_id", "candidate_profile_id", name="uq_job_invites_job_profile"
            ),
        )
        op.create_index(
            "ix_job_invites_candidate_profile_id", "job_invites", ["candidate_profile_id"]
        )
    if not inspector.has_table("conversations"):
        op.create_table(
            "conversations",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("recruiter_id", sa.String(), nullable=False),
            sa.Column("recruiter_name", sa.String(), nullable=False),
            sa.Column(
                "candidate_profile_id",
                sa.Integer(),
                sa.ForeignKey("candidate_profiles.id"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint(
                "recruiter_id", "candidate_profile_id", name="uq_conversations_recruiter_profile"
            ),
        )
        op.create_index(
            "ix_conversations_candidate_profile_id", "conversations", ["candidate_profile_id"]
        )
    if not inspector.has_table("messages"):
        op.create_table(
            "messages",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "conversation_id",
                sa.Integer(),
                sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("from_recruiter", sa.Boolean(), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("read_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("job_invites")
    op.drop_column("candidate_profiles", "visible_to_recruiters")
