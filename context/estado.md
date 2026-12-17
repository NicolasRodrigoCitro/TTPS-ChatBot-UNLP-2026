# Estado del proyecto

- **Actualizado:** 2026-12-17T00:00-03:00
- **Entrega del MVP:** 2026-12-18 por la tarde, presentada en local (D-003).

<!-- Punto de entrada para retomar el trabajo sin el historial del chat. Mantenlo corto: es una foto del presente, no un historial (para eso está git). Lo actualiza el agente al cerrar trabajo relevante. -->

## Retomar sin historial

1. Lee este archivo y `AGENTS.md`.
2. Revisa `git status` y `git log -n 5 --oneline`.
3. Lee solo las specs y decisiones enlazadas abajo que correspondan a la tarea.

## Estado actual

- **Rama de trabajo:** `frontend`. Antes de implementar se va a integrar `dev`, que tiene las conversaciones (RF 07 a RF 11) y ya no tiene el código de WhatsApp.
- **Frontend** (Angular 22 + Ionic 9): es un punto de partida desactualizado. Solo funciona contra `backend-falso` y no cumple D-004 ni D-005: le faltan el widget, la identidad visual, la persistencia, cancelar y Markdown. Hay que rehacerlo.
- **API de chat:** no existe para el frontend. La implementamos nosotros (D-005), incluido el guardado de la conversación.
- **Documentación:** decisiones D-001 a D-006 en `context/decisiones.md`; referencias (SRS, identidad visual, mockups, trazabilidad) en `context/referencias/`.
- **Taiga:** proyecto `TTPS` (ID 1814508, slug `nicolasrodrigocitro-ttps`). Hay 20 historias con etiquetas de capa (D-006). La tabla historia ↔ RF ↔ mockups está en `referencias/trazabilidad.md`.

## En curso

- **Backlog de Taiga coordinado (2026-12-17):** hay comentarios con cambios propuestos en las US #2 a #13, historias nuevas #14 a #20 y la plantilla en la wiki (`plantilla-historia-de-usuario`). Falta que una persona aplique los comentarios a las descripciones, archive la US #1, agregue la etiqueta `backend` a la US #5 y decida si unifica las US #12 y #13.

## Siguiente paso

1. Integrar `dev` en `frontend`. Lo hace el usuario.
2. Después de integrar (D-007): eliminar lo que queda de WhatsApp (`src/utils/phone_utils.py`, `tests/test_whatsapp.py`, las dependencias `twilio` y `phonenumbers`, y las menciones en `backend-flask/README.md`), instalar `pytest` como dependencia de desarrollo y completar en `AGENTS.md` los comandos de test del backend.
3. Escribir la spec del contrato de la API de chat (US #16, skill `spec`): enviar mensaje, recuperar conversación, cancelar, errores y tiempos de espera.
4. Implementar en el orden de prioridades de D-003. Cuando la API real sea estable, eliminar `backend-falso/` (D-007).

## Pendientes fuera del MVP (D-003)

- Preguntas frecuentes: listado y consulta en el chat, y gestión desde el backoffice.
- Ajustes del backoffice.
- Caso "sin información" (escenario 3 de la US #3): necesita que n8n devuelva una respuesta con estructura (`{estado, respuesta}`).
- Marcar como inactiva en el backend una conversación que el usuario eliminó (D-005).
- RNF 03: credenciales, URLs y token del webhook en variables de entorno (importante después del MVP).
- Datos personales escritos por el estudiante en sus consultas.
- Pasar a Flask el manejo del contexto de la conversación (recomendado en D-005; el equipo lo está discutiendo).

## Problemas conocidos

- **Bug en `dev`:** `conversation_controller.view` lee `conversacion.mensajes` antes de comprobar si la conversación existe, así que con un UUID inexistente devuelve un error 500 (US #11).
- **Workflow n8n v9.1:** tiene una URL de ngrok vieja y la memoria con `contextWindowLength: 0` (D-005 la pasa a unos 10).
- **Frontend sin verificar:** no se pudo compilar ni probar porque `node` no arrancaba en esta máquina (falta `libsimdjson.so.37`). Probablemente fallan `chat.page.spec.ts` y `alert-service.spec.ts`.
- **`.claude/` ignorado en `dev`:** su `.gitignore` lo excluye, así que los permisos del MCP no se comparten con el equipo. Se va a corregir en `dev`.
- **Permisos del rol "AGENT" en Taiga:** puede editar páginas de la wiki y borrar enlaces, lo que D-001 no permite. Un administrador tiene que quitar esos permisos.
