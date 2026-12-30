"""Let one person be invited to several jobs.

candidates.email was unique, so a person could hold one invitation in the whole
system. It is now unique per job post.

Downgrading fails if someone has been invited to more than one job by then.

Revision ID: 007
Revises: 006
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PER_JOB = "uq_candidates_job_post_id_email"


def upgrade() -> None:
    # Databases built with create_all and then stamped may already have the new rule.
    constraints = sa.inspect(op.get_bind()).get_unique_constraints("candidates")
    for constraint in constraints:
        if constraint["column_names"] == ["email"]:
            op.drop_constraint(constraint["name"], "candidates", type_="unique")
    if PER_JOB not in {constraint["name"] for constraint in constraints}:
        op.create_unique_constraint(PER_JOB, "candidates", ["job_post_id", "email"])


def downgrade() -> None:
    op.create_unique_constraint("candidates_email_key", "candidates", ["email"])
    op.drop_constraint(PER_JOB, "candidates", type_="unique")
