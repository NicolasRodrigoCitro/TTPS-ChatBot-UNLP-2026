# Configuración de Claude Code para trabajar con worktrees

Fecha: 2026-12-22 (-03:00) · Claude Code 2.1.355 · Rama: `dev` (`6075f31`), cambios sin commit

## Resumen

**Objetivo:** que el agente pueda crear, modificar y borrar worktrees por su cuenta, que pida permiso para pasar el trabajo a una rama y que nunca haga push, PR ni cambios en `dev`.

**Estado:** funciona. Se comprobó el ciclo completo: crear un worktree, hacer un commit, pasarlo a una rama y borrar el worktree. Queda un límite con las ramas que divergieron (ver "Pendiente").

**Motivo:** varias sesiones comparten la carpeta del repositorio, y una carpeta solo puede tener una rama activa. Un worktree le da a cada trabajo su propia carpeta, con el mismo historial de Git.

## Flujo acordado

1. El agente crea un worktree sin rama en `.claude/worktrees/<tema>`, desde `dev` o desde la rama que va a continuar.
2. Trabaja y hace commits ahí, sin pedir permiso.
3. Al terminar, resume los cambios y pide permiso para pasarlos a `feature/<funcionalidad>`, `fix/<arreglo>` o similar.
4. Con la aprobación, crea la rama o integra los commits en ella. Nunca en `dev` ni en `main`.
5. El usuario hace el push y el PR.

## Cambios por archivo

| Archivo | Qué controla | ¿Se versiona? |
|---|---|---|
| `.claude/settings.json` | Configuración del proyecto | Sí |
| `.claude/settings.local.json` | Permisos de esta computadora | No |
| `.claude/hooks/comandos-prohibidos.txt` | Comandos bloqueados | Sí |
| `CLAUDE.md` | Instrucciones para Claude Code | Sí |
| `AGENTS.md` | Instrucciones para cualquier agente | Sí |
| `.gitignore` | Archivos que Git ignora | Sí |

### `.claude/settings.json`

```json
"worktree": { "bgIsolation": "none", "baseRef": "head" }
```

- **`baseRef: "head"`** (nuevo): los worktrees que crea la propia herramienta (`claude --worktree`) parten del commit actual. Por defecto parten de `origin/main`. No afecta a `git worktree add`, donde la base se escribe en el comando.
- **`bgIsolation: "none"`** (ya estaba): las sesiones en segundo plano pueden editar la carpeta principal. Con `"worktree"` no podrían, y ahí está hoy el trabajo sin commit.

### `.claude/settings.local.json`

**`sandbox.excludedCommands`**: comandos que se ejecutan fuera del sandbox, porque este deja `.git/worktrees` en solo lectura. Siguen pasando por los permisos y por el hook.

| Patrón | Para qué | Resultado |
|---|---|---|
| `git worktree add *` | Crear worktrees | Funciona |
| `git worktree remove --force .claude/worktrees/*` | Borrarlos, aunque tengan cambios | Funciona |
| `git worktree remove .claude/worktrees/*` | Borrarlos si están limpios | Sin probar |
| `git add *` y `git commit *` | Hacer commits desde dentro del worktree | Funciona |

`git add` y `git commit` también quedan fuera del sandbox en la carpeta principal. Cada comando debe ir solo: encadenado con otros, sigue dentro del sandbox.

**`permissions.ask`**: comandos que piden confirmación.

- `Bash(git fetch . *)`: pasar commits a una rama existente. El comando funciona; el agente no puede ver si apareció la confirmación.
- `Bash(git -C .claude/worktrees/* merge *)`: merge en un worktree. Hoy no tiene efecto práctico, porque ese comando falla dentro del sandbox.

Las claves `enableAllProjectMcpServers` y `enabledMcpjsonServers` ya existían y no cambiaron.

### `.claude/hooks/comandos-prohibidos.txt`

El script `bloquear-comandos.sh` compara cada comando de Bash con estos patrones y lo frena si coincide. El script no cambió; los patrones sí:

| Acción | Antes | Ahora |
|---|---|---|
| Push | Bloqueado a `dev`, a `main` o con `--force` | Bloqueado siempre |
| `gh pr create` y `gh pr merge` | Permitido | Bloqueado |
| `merge`, `pull`, `rebase`, `cherry-pick`, `am` | Permitido | Solo con `git -C .claude/worktrees/...` |
| Forzar, mover, recrear o borrar `dev` y `main` | Permitido | Bloqueado |
| `reset --hard` y `clean -f` | Bloqueado | Solo con `git -C .claude/worktrees/...` |

También se corrigió un hueco: los patrones anteriores no reconocían opciones intermedias, como en `git -C carpeta push`.

### `CLAUDE.md`

- **Ramas y worktrees** (nuevo): describe el flujo acordado. Además, prohíbe cambiar de rama en la carpeta principal, borrar worktrees de otra sesión o con trabajo sin pasar a una rama, y levantar Docker desde un worktree.
- **Mensajes de commit** (nuevo): sin líneas de coautoría ni de atribución.

### `AGENTS.md`

En "Git", la regla sobre push directo a `dev` y `main` ahora dice que el agente no hace push ni PR, ni integra trabajo en esas ramas. Los demás cambios pendientes de este archivo son de otros trabajos.

### `.gitignore`

Se añadió `.claude/worktrees/`, para que los worktrees no aparezcan como archivos nuevos.

### Fuera del repositorio

- **Memoria del agente** (`sesiones-paralelas.md`): guarda estas preferencias.
- **`~/.claude/settings.json`**: no se modificó. Ya pedía confirmación para `git push *`; ahora el hook lo bloquea antes.

## Pruebas

| Prueba | Resultado |
|---|---|
| Crear un worktree sin rama desde `dev` | Correcto |
| `git add` y `git commit` desde dentro del worktree | Correcto, sin coautoría en el mensaje |
| Pasar el commit a una rama nueva con `git branch` | Correcto |
| Pasar el commit a una rama existente con `git fetch .` | Correcto desde la carpeta principal; falla desde el worktree |
| Intentar que una rama retroceda con `git fetch .` | Git lo rechaza, como se espera |
| `dev` después del ciclo | Sin cambios |
| Borrar el worktree y las ramas de prueba | Correcto |
| Hook con 43 comandos simulados (26 a bloquear, 17 a permitir) | 43 correctos |

**Descartado:** los patrones `git -C .claude/worktrees/* ...` y `git -C *`. Con ellos, `git add` siguió fallando: en las pruebas, las exclusiones no se aplicaron a los comandos `git -C`.

No quedaron worktrees ni ramas de prueba.

## Pendiente

### 1. Ramas que divergieron

`git fetch .` solo avanza una rama si el worktree partió de su último commit. Si la rama recibió otros commits después, hace falta un merge, que el agente no puede hacer: el hook lo bloquea en la carpeta principal y el sandbox lo impide en el worktree. En ese caso lo hace el usuario. Para evitarlo, el worktree debe crearse desde la rama de destino.

Por el mismo motivo, el agente no puede usar `git restore` ni `git reset` en un worktree. Para descartar todo, borra el worktree.

### 2. Hacer commit de esta configuración

Un worktree solo incluye archivos con commit. Hasta entonces, los nuevos traen el hook y las reglas anteriores. Por eso conviene abrir las sesiones en la carpeta principal.

## Límites

- **El hook compara texto.** No cubre todas las variantes de un comando y puede bloquear uno que solo mencione `git push`.
- **Algunas reglas dependen de que el agente las siga**, como pedir permiso antes de crear una rama o no borrar worktrees ajenos.
- **Docker no se aísla.** Los puertos y nombres de contenedores son fijos, y los datos usan rutas relativas.
- **Los archivos ignorados no se copian.** Cada worktree necesita su `.env` y sus dependencias instaladas.
