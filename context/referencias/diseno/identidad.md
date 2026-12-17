# Identidad visual · Asistente conversacional

Transcripción de [`guia-visual.png`](guia-visual.png) (fuente: Drive /Identidad). La guía deriva de la aplicación de Gestión Docente de la Facultad de Informática (UNLP). Si este archivo y la imagen difieren, manda la imagen.

## Paleta

| Nombre | Hex | Uso |
|---|---|---|
| Rojo institucional | `#9B0A19` | Header, botón Enviar, acciones |
| Rojo oscuro | `#7A0813` | Hover / presionado |
| Rojo tenue | `#FBECEB` | Fondos de error y chips |
| Gris panel | `#F5F5F6` | Fondo del hilo de chat |
| Gris encabezado | `#EBEBEC` | Cabeceras de panel de la app |
| Borde | `#D9D9DC` | Líneas y contornos |
| Texto | `#2B2B2E` | Texto principal |

Observado en los mockups, no en la paleta: el header del asistente es un degradado de rojo institucional a rojo oscuro; el indicador de "en línea" junto a "Facultad de Informática" es un punto verde; el texto secundario (subtítulos, horas, notas) es gris medio.

## Tipografía

- **Familia:** Helvetica Neue / Arial (sans-serif del sistema, igual que la app de referencia).
- **Tamaños:** título 15.5 px bold · texto 14 px · nota 11 px.

## Iconografía de interacciones

Íconos de trazo lineal y redondeado dentro de un círculo. El estilo coincide con [Lucide](https://lucide.dev) (inferido por la forma; la guía no nombra la librería). El nombre de Lucide es una sugerencia para buscar el equivalente.

| Acción | Requisito / contexto | Detalle | Ícono (Lucide, sugerido) | Estilo |
|---|---|---|---|---|
| Enviar | RF00 | Habilitado con texto | `send` | Círculo rojo, ícono blanco |
| Enviar (sin texto) | RF00 | Deshabilitado | `send` | Círculo gris, ícono blanco |
| Abortar | RF03 | Reemplaza a "Enviar" mientras se espera | `square` | Círculo blanco con borde rojo, cuadrado rojo |
| Nueva conversación | RF04 · RF05 | Pide confirmación | `message-circle-plus` | Círculo rojo |
| Botón flotante | Acceso | Abre el asistente | `message-circle-more` | Círculo rojo |
| Pantalla completa | Widget | Solo desktop | `maximize-2` | Círculo rojo |
| Reducir a ventana | Widget | Solo desktop | `minimize-2` | Círculo rojo |
| Abrir en otra pestaña | Widget | Solo desktop | `external-link` | Círculo rojo |
| Minimizar | Widget / Mobile | Conserva la sesión | `chevron-down` | Círculo rojo |
| Advertencia / error | RF06 | — | `triangle-alert` | Círculo rojo tenue, ícono rojo |
| Reintentar | RF06 | — | `rotate-cw` | Círculo rojo tenue, ícono rojo |

El avatar del asistente es un robot (`bot`) blanco sobre círculo rojo (o rojo sobre blanco en el header). El ícono "Favorito" pertenece al backoffice y se definirá en esa etapa.

## Componentes

| Componente | Aspecto |
|---|---|
| Mensaje del asistente | Burbuja blanca con borde `#D9D9DC`, alineada a la izquierda, avatar de robot al costado |
| Mensaje del usuario | Burbuja rojo institucional, texto blanco, alineada a la derecha |
| Error recuperable | Ícono de advertencia + burbuja rojo tenue con texto rojo oscuro en negrita |
| Chip de pregunta frecuente | Píldora blanca con borde rojo tenue y texto rojo (p. ej. "¿Cuándo son las consultas?") |
| Botón primario | Fondo rojo institucional, texto blanco en negrita (p. ej. "Eliminar e iniciar nueva") |
| Botón secundario | Fondo blanco, borde gris, texto oscuro (p. ej. "Cancelar") |
| Campo de consulta | Píldora con borde gris, placeholder "Escribe tu consulta…", botón Enviar circular dentro del campo |

Elementos recurrentes en los mockups:

- Pie bajo el campo: candado + "Anónimo · La IA puede cometer errores" (RNF 05).
- Header: avatar, "Asistente virtual" y "● Facultad de Informática", con las acciones de la tabla de íconos a la derecha.
- Estado vacío: ícono de chat grande, "¿En qué puedo ayudarte?", subtítulo "Consulta sobre cursadas, finales, cartelera y trámites de la Facultad de Informática." y la lista de preguntas frecuentes.
- Consulta cancelada: chip gris centrado "Cancelaste la consulta.".
- Las respuestas del asistente tienen formato enriquecido (negritas, listas), así que el frontend debe mostrar Markdown.
