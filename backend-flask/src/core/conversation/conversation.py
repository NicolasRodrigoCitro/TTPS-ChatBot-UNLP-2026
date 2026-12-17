from datetime import datetime
from typing import List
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

class Conversacion(Base):
    __tablename__ = "conversaciones"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    titulo: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
    )
    fecha_ultima_interaccion: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
    )
    es_favorita: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False, #observar si se hace dato duplicado.
        server_default=text("false"),
    )
    activa: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    # Relación 1 a N: una conversación tiene muchos mensajes
    mensajes: Mapped[List["Mensaje"]] = relationship(
        back_populates="conversacion",
        order_by = "Mensaje.fecha_hora",
    )

    __table_args__ = (
        # Índice para listado paginado ordenado por última interacción (HU #9)
        Index(
            "idx_conversaciones_ultima_interaccion",
            fecha_ultima_interaccion.desc(),
        ),
    )