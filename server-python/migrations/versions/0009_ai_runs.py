"""AI 调用统计与反馈。"""

from alembic import op

from app.db.models.ai import AiRun

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    AiRun.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    AiRun.__table__.drop(op.get_bind(), checkfirst=True)
