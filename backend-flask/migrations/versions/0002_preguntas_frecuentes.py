"""Preguntas frecuentes (D-016, D-027).

Revisión: 0002
Anterior: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "faqs",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("pregunta", sa.String(200), nullable=False),
        sa.Column("respuesta", sa.String(1000), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(10), nullable=False),
        sa.Column("origen", sa.String(10), nullable=False),
        sa.Column("fecha_creacion", sa.DateTime(), nullable=False),
        sa.Column("fecha_actualizacion", sa.DateTime(), nullable=False),
        sa.Column("fecha_eliminacion", sa.DateTime(), nullable=True),
        sa.CheckConstraint("estado IN ('BORRADOR', 'PUBLICADA', 'INACTIVA')", name="chk_faqs_estado"),
        sa.CheckConstraint("origen IN ('MANUAL', 'SUGERIDA')", name="chk_faqs_origen"),
    )
    op.create_index("idx_faqs_estado_orden", "faqs", ["estado", "orden"])

    op.create_table(
        "faq_consultas",
        sa.Column("mensaje_id", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("faq_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["mensaje_id"], ["mensajes.id"],
                                name="fk_faq_consultas_mensaje", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["faq_id"], ["faqs.id"],
                                name="fk_faq_consultas_faq", ondelete="RESTRICT"),
    )
    op.create_index("ix_faq_consultas_faq_id", "faq_consultas", ["faq_id"])


def downgrade():
    raise NotImplementedError("Volver atrás borraría las preguntas frecuentes: corrige con una revisión nueva.")
