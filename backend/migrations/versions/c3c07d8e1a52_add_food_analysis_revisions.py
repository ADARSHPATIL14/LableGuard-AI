"""Add versioned food assessments without rewriting inspection data."""

from alembic import op
import sqlalchemy as sa

revision = "c3c07d8e1a52"
down_revision = "8fc65b40dc19"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "food_analysis_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("inspection_id", sa.Integer(), sa.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.UniqueConstraint("inspection_id", "fingerprint", name="uq_food_analysis_input"),
    )
    op.add_column("inspections", sa.Column("food_analysis_fingerprint", sa.String(64), nullable=True))


def downgrade():
    with op.batch_alter_table("inspections") as batch:
        batch.drop_column("food_analysis_fingerprint")
    op.drop_table("food_analysis_revisions")
