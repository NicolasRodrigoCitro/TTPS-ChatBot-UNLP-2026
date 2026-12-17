---
name: spec
description: "Spec-driven development proporcional: escribir, acordar y mantener una spec viva en context/specs/ antes de implementar un cambio grande, entre componentes o difícil de revertir (modelo de datos, migraciones, contratos de API, permisos, seguridad). Usar también cuando el usuario pide una spec, un plan detallado o retomar una spec existente."
---

# Spec viva

Para cambios grandes, primero se acuerda **qué** y **cómo comprobarlo**, y después se implementa. La spec es corta, se escribe para que la use un agente y se mantiene al día: al terminar debe describir lo que realmente se construyó.

## Cuándo sí y cuándo no

- **Sí:** el cambio toca varios componentes, el modelo de datos, migraciones, contratos de API, permisos o seguridad; hay decisiones de producto abiertas; o el usuario la pide.
- **No:** bugs acotados, ajustes locales o cambios fáciles de revertir. Basta un plan breve en el chat (ver `AGENTS.md`). No conviertas la spec en un trámite.

## Flujo

1. **Entender.** Lee `context/estado.md`, las decisiones y specs relacionadas y el código afectado. Separa lo que existe, lo que pide la especificación externa (`context/referencias/`) y lo que falta decidir.
2. **Preguntar** solo lo que bloquea: decisiones de negocio, permisos, contratos o persistencia. Agrupa las preguntas en un mensaje.
3. **Escribir** `context/specs/<area>-<nombre>.md` con la plantilla `plantilla-spec.md` de esta skill. Lo esencial son los **criterios de aceptación verificables**: son lo que luego se comprueba.
4. **Acordar.** Presenta un resumen y pide conformidad. Una decisión tomada en este punto va además a `context/decisiones.md`.
5. **Implementar por tareas**, marcando las casillas a medida que se completan. Si el código contradice la spec, para y avisa; no adaptes la spec en silencio.
6. **Verificar contra los criterios**: cada criterio queda comprobado (con qué comando o prueba) o marcado como no verificado, con el motivo. Para cambios no triviales, pide una revisión con contexto limpio (subagente `reviewer`).
7. **Cerrar.** Actualiza el estado de la spec, registra las desviaciones respecto de lo planeado y actualiza `context/estado.md`.

## Reglas

- Mínima y ejecutable: sin repetir lo que ya está en `AGENTS.md` ni en el código.
- Si hay decisiones bloqueantes, la spec queda en estado `borrador` y se avanza con lo independiente.
- Fechas en ISO 8601 con la zona horaria de `AGENTS.md`.
