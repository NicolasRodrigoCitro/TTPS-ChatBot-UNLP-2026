"""Esquema inicial: las tablas anteriores a las preguntas frecuentes.

Revisión: 0001
Anterior: ninguna
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("nombre", sa.String(50), nullable=False),
        sa.Column("apellido", sa.String(50), nullable=False),
        sa.Column("email", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("system_admin", sa.Boolean(), nullable=False),
        sa.Column("role", sa.Enum("ADMIN", name="user_role"), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("title", sa.String(120), nullable=True),
        sa.Column("description", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(255), nullable=False),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "system_config",
        sa.Column("key", sa.String(50), primary_key=True),
        sa.Column("value", sa.Text(), nullable=True),
    )

    op.create_table(
        "conversaciones",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("titulo", sa.String(50), nullable=False),
        sa.Column("fecha_creacion", sa.DateTime(), nullable=False,
                  server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("fecha_ultima_interaccion", sa.DateTime(), nullable=False,
                  server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("es_favorita", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.create_index("idx_conversaciones_ultima_interaccion", "conversaciones",
                    [sa.text("fecha_ultima_interaccion DESC")])

    op.create_table(
        "estados_respuesta",
        sa.Column("id", sa.SmallInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("nombre", sa.String(20), nullable=False, unique=True),
    )

    op.create_table(
        "mensajes",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("conversacion_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("autor", sa.String(10), nullable=False),
        sa.Column("contenido", sa.Text(), nullable=False),
        sa.Column("estado_respuesta_id", sa.SmallInteger(), nullable=True),
        sa.Column("fecha_hora", sa.DateTime(), nullable=False,
                  server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["conversacion_id"], ["conversaciones.id"],
                                name="fk_mensajes_conversacion", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["estado_respuesta_id"], ["estados_respuesta.id"],
                                name="fk_mensajes_estado_respuesta", ondelete="RESTRICT"),
        sa.CheckConstraint("autor IN ('USUARIO', 'BOT')", name="chk_mensajes_autor"),
        sa.CheckConstraint(
            "(autor = 'USUARIO' AND estado_respuesta_id IS NULL) OR "
            "(autor = 'BOT' AND estado_respuesta_id IS NOT NULL)",
            name="chk_mensajes_estado_respuesta",
        ),
    )
    op.create_index("idx_mensajes_conv_fecha", "mensajes",
                    ["conversacion_id", sa.text("fecha_hora ASC")])


def downgrade():
    raise NotImplementedError("Volver atrás borraría todos los datos: corrige con una revisión nueva.")
