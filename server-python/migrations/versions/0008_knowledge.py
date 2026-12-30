"""购物指南文档和文本分块。"""

from alembic import op

from app.db.models.ai import KnowledgeDocument

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    KnowledgeDocument.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    KnowledgeDocument.__table__.drop(op.get_bind(), checkfirst=True)
