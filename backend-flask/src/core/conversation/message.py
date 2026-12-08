from datetime import datetime
from typing import Optional
from src.core.database import Base
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Mensaje(Base):
    __tablename__ = "mensajes"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True,
    )
    conversacion_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "conversaciones.id",
            name="fk_mensajes_conversacion",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    #Autor vindica quien generó el mensaje, sea un usuario o el bot IA.
    autor: Mapped[str] = mapped_column( 
        String(10),
        nullable=False,
    )
    contenido: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    estado_respuesta_id: Mapped[Optional[int]] = mapped_column(
        SmallInteger,
        ForeignKey(
            "estados_respuesta.id",
            name="fk_mensajes_estado_respuesta",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
    )

    # Relaciones para acceder directo a los objetos relacionados en Python
    conversacion: Mapped["Conversacion"] = relationship(
        back_populates="mensajes"
    )
    estado_respuesta: Mapped[Optional["EstadoRespuesta"]] = relationship(
        back_populates="mensajes"
    )

    __table_args__ = (
        CheckConstraint(
            "autor IN ('USUARIO', 'BOT')",
            name="chk_mensajes_autor",
        ),
        CheckConstraint(
            "(autor = 'USUARIO' AND estado_respuesta_id IS NULL) OR "
            "(autor = 'BOT' AND estado_respuesta_id IS NOT NULL)",
            name="chk_mensajes_estado_respuesta",
        ),
        # Índice para historial cronológico de una conversación (HU #6 y HU #11)
        Index(
            "idx_mensajes_conv_fecha",
            conversacion_id,
            fecha_hora.asc(),
        ),
    )