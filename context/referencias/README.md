# Referencias

Material externo y de apoyo del proyecto. Antes de implementar, contrasta estas fuentes con el código: un documento no prueba que algo esté implementado.

## Precedencia

Si dos fuentes se contradicen, manda la de más arriba:

1. **SRS**: requisitos acordados con el cliente.
2. **Historias de usuario** (Taiga): cómo y cuándo se implementa cada requisito.
3. **Mockups e identidad visual**: aspecto y comportamiento de pantallas.

Si una fuente de menor rango contradice a una de mayor rango, no se resuelve en silencio: se anota en las discrepancias de [trazabilidad.md](trazabilidad.md) y se consulta al equipo.

## Índice

| Fuente | Ubicación | Origen | Rol |
|---|---|---|---|
| SRS | [SRS.md](SRS.md) | Acordado con el cliente (Facultad de Informática) | Requisitos: fuente de verdad (RF 00 a RF 11, RNF 00 a RNF 05) |
| Historias de usuario | Taiga, proyecto `TTPS` (MCP `taiga`) | Taiga | Backlog: el contenido y el estado viven en Taiga, no se copian aquí |
| Trazabilidad | [trazabilidad.md](trazabilidad.md) | Elaboración propia | Historia (ref, título, fecha de consulta) ↔ RF ↔ mockups, y discrepancias |
| Guía visual | [diseno/guia-visual.png](diseno/guia-visual.png) | Drive /Identidad | Paleta, tipografía, íconos y componentes (original) |
| Identidad (texto) | [diseno/identidad.md](diseno/identidad.md) | Transcripción de la guía visual | Versión consultable de la guía; si difiere, manda la imagen |
| Mockups | [diseno/mockups/](diseno/mockups/) | Drive /Mockups | Pantallas de referencia del chat, en `desktop-*` y `mobile-*` |
| Propuestas | [diseno/propuestas/](diseno/propuestas/) | Elaboración propia (agente) | Mockups HTML de cambios acordados con Pedro: `faq-backoffice.html` (backoffice de preguntas frecuentes, D-027; se eligió la alternativa B, con correcciones que el archivo no refleja) |

## Mockups

Nombres con el formato `<dispositivo>-<variante>-<estado>`:

- **Dispositivo:** `desktop` (widget sobre Gestión Docente, expandido o en pestaña propia) y `mobile`.
- **Estados:** `boton-flotante`, `boton-en-curso`, `vacio`, `escribiendo`, `enviando`, `cargando`, `respuesta`, `abortada`, `error`, `confirmar`, `faq`/`Afaq`, `minimizado`.

El backoffice (RF 07 a RF 11) no tiene mockups todavía.
