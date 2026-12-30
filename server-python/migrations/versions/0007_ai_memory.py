"""买家 AI 会话和偏好。初始迁移已按最新模型建表时跳过。"""

from alembic import op

from app.db.models.ai import Conversation, Preference

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    for model in (Conversation, Preference):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in (Preference, Conversation):
        model.__table__.drop(op.get_bind(), checkfirst=True)
