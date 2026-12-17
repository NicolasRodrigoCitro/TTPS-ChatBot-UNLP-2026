---
name: configurar-agentes
disable-model-invocation: true
description: "Completa o re-sincroniza la configuración de agentes del proyecto (AGENTS.md, CLAUDE.md, permisos y hooks, context/) a partir del repositorio y de preguntas al usuario. Usar al importar las plantillas, cuando un proyecto nuevo toma decisiones de stack o arquitectura, o cuando la configuración quedó desactualizada."
---

# Configurar agentes

Adapta al proyecto actual las plantillas de configuración de agentes. La parte genérica (cómo trabajar, verificar, reportar) se conserva. La parte específica está marcada con `{{CLAVE}}` y un comentario `<!-- COMPLETAR {{CLAVE}}: … -->` que explica qué va ahí.

## 1. Detectar la situación

```bash
grep -rnE '\{\{[A-Z_]+\}\}' --exclude-dir=configurar-agentes AGENTS.md CLAUDE.md .claude .agents context 2>/dev/null
git status --short | head; git log --oneline -n 20 2>/dev/null; ls -A
```

- **Primera configuración, proyecto existente:** hay marcadores y hay código.
- **Primera configuración, proyecto nuevo:** hay marcadores y poco o nada de código.
- **Re-sincronización:** no quedan marcadores. Compara `AGENTS.md` con el repositorio, propone los cambios como diff y aplícalos solo con el visto bueno del usuario.

## 2. Relevar (solo lectura)

Infiere todo lo posible antes de preguntar:

- `README*`, documentación existente, `context/referencias/` (consigna, especificaciones);
- estructura de carpetas, manifiestos y versiones (`pyproject.toml`, `package.json`, `go.mod`, `pom.xml`…), scripts de desarrollo, tests, lint y build;
- arquitectura real por capas, autenticación y autorización, manejo de errores, tests y fixtures, persistencia y migraciones;
- `.env.example` y plantillas similares. **Nunca** leas `.env` reales, credenciales ni tokens;
- `.gitignore` y el historial de git.

Anota de qué archivo sale cada dato.

## 3. Preguntar lo que no se puede inferir

Un solo mensaje (o la herramienta de preguntas si está disponible), solo con lo que falte:

1. Qué es el proyecto, para quién y en qué etapa está.
2. Documentos de referencia (consigna, especificación) y dónde están.
3. Equipo y reparto de responsabilidades, o si trabaja solo.
4. Decisiones ya tomadas que no se reabren.
5. Partes fuera de alcance.
6. Reglas de dominio críticas que no se vean en el código.
7. Zona horaria (p. ej. `-03:00`).
8. **Proyecto nuevo:** el stack y la arquitectura decididos. Si aún no están decididos, ofrece analizarlos juntos con la skill `mentor` antes de completar esas secciones.

Lo que el usuario no sepa todavía queda como `Por definir.`, seguido de `<!-- PENDIENTE: qué falta -->`.

## 4. Completar

| Clave | Archivo | Contenido |
| --- | --- | --- |
| `NOMBRE_PROYECTO` | `AGENTS.md` | Nombre del sistema. |
| `DESCRIPCION_PROYECTO` | `AGENTS.md` | 2-4 frases: qué es, para quién y en qué etapa está. |
| `ESTRUCTURA_REPOSITORIO` | `AGENTS.md` | Carpetas, función y fuera de alcance. |
| `STACK_Y_COMANDOS` | `AGENTS.md` | Tabla por componente con comandos y carpeta desde donde se ejecutan. |
| `ARQUITECTURA` | `AGENTS.md` | Capas con rutas, qué reutilizar, qué no existe o está prohibido. |
| `REGLAS_DOMINIO` | `AGENTS.md` | Roles, permisos, alcance de datos, invariantes. |
| `DECISIONES_VIGENTES` | `AGENTS.md` | Una línea por decisión, con referencia `D-NNN` a `context/decisiones.md`. |
| `EQUIPO` | `AGENTS.md` (opcional) | Reparto y límites. Si trabaja solo, elimina la sección. |
| `COMO_VERIFICAR` | `AGENTS.md` | Comandos de verificación por componente y requisitos de entorno. |
| `REFERENCIAS` | `AGENTS.md` (opcional) | Documentos clave de `context/referencias/`. |
| `RESTRICCIONES_SEGURIDAD` | `AGENTS.md` (opcional) | Reglas de seguridad propias del proyecto. |
| `ZONA_HORARIA` | `AGENTS.md` | Desplazamiento horario, p. ej. `-03:00`. |
| `FECHA` | `context/*.md` | Fecha y hora actual en ISO 8601 con zona horaria. |

Reglas:

- **Solo hechos verificados o confirmados por el usuario.** Cita rutas reales; no inventes comandos ni versiones.
- Reemplaza cada `{{CLAVE}}` y borra su comentario `COMPLETAR`. Las secciones opcionales que no apliquen se eliminan enteras.
- **`AGENTS.md` contiene solo lo estable.** Lo que caduca pronto (qué está hecho, errores conocidos, próximos pasos) va a `context/estado.md`. Objetivo: menos de 200 líneas.
- Registra en `context/decisiones.md` las decisiones vigentes que mencione el usuario, con su motivo.

### Permisos y hooks (`.claude/`)

- `.claude/hooks/comandos-prohibidos.txt`: añade en la sección "Del proyecto" los comandos destructivos propios (reset de base de datos, downgrade de migraciones, deploys, borrado de volúmenes) y comprueba que el hook los bloquea:
  ```bash
  printf '{"tool_input":{"command":"<comando>"}}' | .claude/hooks/bloquear-comandos.sh; echo $?   # 2 = bloqueado
  ```
- `.claude/settings.json`:
  - Si el usuario quiere menos confirmaciones, propón añadir a `permissions.allow` los comandos de verificación de solo lectura (p. ej. `"Bash(npm run lint)"`, `"Bash(poetry run pytest:*)"`).
  - Si el proyecto tiene formateador, propón un hook `PostToolUse` con `matcher` `"Edit|Write"` que lo ejecute.
  - Pide confirmación antes de cambiar este archivo y mantén el JSON válido.
- Si el usuario solo usa otra herramienta (no Claude Code), puede borrar `CLAUDE.md` y `.claude/`. Si solo usa Claude Code, puede borrar `.agents/`.

### `context/`

- Si no existen, crea `context/estado.md` y `context/decisiones.md` a partir de las plantillas, junto con `context/specs/` y `context/referencias/`.
- **Versionado:** recomienda versionar `context/` con el código. Así las specs y decisiones se revisan en los PRs, se comparten con el equipo y están disponibles en worktrees y clones. Si el usuario prefiere excluirlo, avísale de que los agentes que trabajen aislados en un worktree no lo verán. Decide él; no cambies `.gitignore` por tu cuenta.

## 5. Verificar

```bash
grep -rnE '\{\{[A-Z_]+\}\}|<!-- COMPLETAR' --exclude-dir=configurar-agentes AGENTS.md CLAUDE.md .claude .agents context   # sin resultados
python3 -m json.tool .claude/settings.json > /dev/null && echo settings-ok
wc -l AGENTS.md
```

Comprueba que las rutas y los comandos citados existan, o que estén marcados `Por definir`.

## 6. Reportar

- Archivos creados o modificados.
- Claves completadas desde el repositorio (con su fuente) y desde respuestas del usuario.
- Secciones eliminadas y pendientes marcados.
- Siguiente paso sugerido. En un proyecto nuevo, normalmente: definir el stack con `mentor` (si falta) o escribir la primera spec con `spec`.
