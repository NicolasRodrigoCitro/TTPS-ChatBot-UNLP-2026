from typing import Optional

MAX_TITULO_LEN = 50
TITULO_POR_DEFECTO = "Nueva conversación"


def generar_titulo_conversacion(mensaje: Optional[str] = None) -> str:
    """Genera el título de una conversación a partir de los primeros 50 caracteres
    de un mensaje (HU #5). Si no se recibe un mensaje válido, devuelve un título
    por defecto para usar hasta que esté integrado el frontend.
    """
    if not mensaje:
        return TITULO_POR_DEFECTO

    texto_limpio = " ".join(mensaje.strip().split())
    if not texto_limpio:
        return TITULO_POR_DEFECTO

    return texto_limpio[:MAX_TITULO_LEN]