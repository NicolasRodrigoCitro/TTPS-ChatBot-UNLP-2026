"""Modelos de las preguntas frecuentes.

Son tablas nuevas: hasta adoptar Alembic no se modifican las existentes (D-017).
La marca de que un mensaje vino de una pregunta frecuente va en `faq_consultas`, no en
una columna de `mensajes`.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base

MAX_QUESTION_LENGTH = 200
# La respuesta puede viajar como contexto al agente: se limita por el contexto del
# modelo en CPU (D-023, D-026).
MAX_ANSWER_LENGTH = 1000
# El chat muestra como máximo estas preguntas publicadas (D-016.2).
MAX_PUBLISHED = 6

# Solo para la restricción: la etapa 2 creaba borradores; se tratan como inactivas (D-027).
STATE_DRAFT = "BORRADOR"
STATE_PUBLISHED = "PUBLICADA"
STATE_INACTIVE = "INACTIVA"
ORIGIN_MANUAL = "MANUAL"
ORIGIN_SUGGESTED = "SUGERIDA"


def _utcnow() -> datetime:
    # Como en el resto del esquema: DateTime sin zona, en UTC (D-008).
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Faq(Base):
    __tablename__ = "faqs"

    id: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    pregunta: Mapped[str] = mapped_column(String(MAX_QUESTION_LENGTH), nullable=False)
    respuesta: Mapped[str] = mapped_column(String(MAX_ANSWER_LENGTH), nullable=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # PUBLICADA es "activa" en el backoffice; `orden` es su posición en el chat (1 a MAX_PUBLISHED).
    estado: Mapped[str] = mapped_column(String(10), nullable=False, default=STATE_INACTIVE)
    origen: Mapped[str] = mapped_column(String(10), nullable=False, default=ORIGIN_MANUAL)
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_utcnow)
    fecha_actualizacion: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow, onupdate=_utcnow
    )
    # Borrado lógico (D-027): eliminada, no se ve en ningún lado, pero sus consultas quedan.
    fecha_eliminacion: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        CheckConstraint(
            f"estado IN ('{STATE_DRAFT}', '{STATE_PUBLISHED}', '{STATE_INACTIVE}')",
            name="chk_faqs_estado",
        ),
        CheckConstraint(
            f"origen IN ('{ORIGIN_MANUAL}', '{ORIGIN_SUGGESTED}')",
            name="chk_faqs_origen",
        ),
        Index("idx_faqs_estado_orden", "estado", "orden"),
    )


class FaqConsulta(Base):
    """Mensaje de una conversación que vino de elegir una pregunta frecuente.

    Cada elección guarda dos mensajes (la pregunta y la respuesta) y los dos se marcan:
    el backoffice los distingue, y las sugerencias excluyen la pregunta (US #22).
    """

    __tablename__ = "faq_consultas"

    mensaje_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("mensajes.id", name="fk_faq_consultas_mensaje", ondelete="RESTRICT"),
        primary_key=True,
    )
    faq_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("faqs.id", name="fk_faq_consultas_faq", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
