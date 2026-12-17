from typing import List
from src.core.database import Base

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
from sqlalchemy.orm import  Mapped, mapped_column, relationship

class EstadoRespuesta(Base):
    __tablename__ = "estados_respuesta"

    id: Mapped[int] = mapped_column(
        SmallInteger,
        Identity(always=True),
        primary_key=True,
    )
    nombre: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
    )

    # Relación inversa (opcional, útil para navegar desde un estado a sus mensajes)
    mensajes: Mapped[List["Mensaje"]] = relationship(
        back_populates="estado_respuesta"
    )