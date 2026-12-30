"""Let candidates apply to jobs.

* job_posts.pass_mark: the match score (0-100) that earns an interview invite. Existing
  jobs get NULL, which means invitation only, so none of them is suddenly published.
* job_applications: one application per candidate and job. invitation_id is the interview
  invite it earned, or NULL when the score was below the pass mark.

Revision ID: 008
Revises: 007
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Databases built with create_all and then stamped may already have these.
    inspector = sa.inspect(op.get_bind())
    if "pass_mark" not in {column["name"] for column in inspector.get_columns("job_posts")}:
        op.add_column("job_posts", sa.Column("pass_mark", sa.Integer(), nullable=True))
    if inspector.has_table("job_applications"):
        return
    op.create_table(
        "job_applications",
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
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("pass_mark", sa.Integer(), nullable=False),
        sa.Column("matched_skills", sa.JSON(), nullable=False),
        sa.Column("missing_skills", sa.JSON(), nullable=False),
        sa.Column("invitation_id", sa.String(), sa.ForeignKey("candidates.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "job_post_id", "candidate_profile_id", name="uq_job_applications_job_profile"
        ),
    )
    op.create_index(
        "ix_job_applications_candidate_profile_id", "job_applications", ["candidate_profile_id"]
    )


def downgrade() -> None:
    op.drop_table("job_applications")
    op.drop_column("job_posts", "pass_mark")
