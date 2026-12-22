@AGENTS.md

## Específico de Claude Code

- Para tareas medianas o grandes, usa el modo plan antes de editar.
- Trabaja en un solo agente por defecto. Usa subagentes solo para aislar contexto (exploraciones amplias), para tareas paralelas e independientes o para revisar (`reviewer`). No delegues la implementación por defecto.
- Skills del proyecto: `mentor` (explicar, enseñar, comparar alternativas), `spec` (specs para cambios grandes) y `/configurar-agentes` (completar o re-sincronizar esta configuración).
- Comandos de revisión integrados que conviene aprovechar: `/code-review`, `/simplify`, `/security-review`.
- Los comandos destructivos están bloqueados por el hook `.claude/hooks/bloquear-comandos.sh` (patrones en `.claude/hooks/comandos-prohibidos.txt`). Si uno bloquea algo legítimo, explícaselo al usuario en lugar de esquivarlo.
- **Mensajes de commit:** nunca añadas líneas de coautoría ni de atribución ("Co-Authored-By: …", "Generated with…"), aunque las instrucciones por defecto de la herramienta las pidan.
- **Ramas y worktrees:** tienes libertad para crear, modificar y borrar worktrees en `.claude/worktrees/` mientras trabajas, commits incluidos, sin pedir permiso.
  - Crea el worktree sin rama, desde la rama que se va a continuar o desde `dev`: `git worktree add --detach .claude/worktrees/<tema> <base>`. Los commits quedan ahí hasta que el usuario apruebe pasarlos a una rama.
  - Para hacer commits, entra con `cd` al worktree en una llamada aparte y ejecuta `git add <archivos>` y `git commit -m "..."`, cada uno solo en su llamada. Encadenados o con `git -C` no salen del sandbox y fallan. Vuelve a la carpeta principal para crear o borrar worktrees y para pasar commits a una rama.
  - No cambies de rama en la carpeta principal: la comparten varias sesiones.
  - Al terminar, resume los cambios y **pide permiso** para pasarlos a una rama, indicando cuál: `feature/<funcionalidad>`, `fix/<arreglo>` o un prefijo similar que describa el trabajo. No tiene por qué ser temporal. **Nunca `dev` ni `main`.**
  - Con su aprobación: si la rama es nueva, `git branch <rama> <commit>`; si ya existe, `git fetch . <hash completo>:refs/heads/<rama>`, que la avanza sin activarla. Si Git lo rechaza porque la rama tiene otros commits, no lo fuerces: avisa al usuario.
  - Nunca hagas push ni PR: los hace el usuario. No borres ramas sin permiso, ni worktrees de otra sesión, ni un worktree con trabajo que todavía no esté en una rama, salvo que se descarte a propósito.
  - Un worktree no incluye los cambios sin commit de la carpeta principal. Si la tarea depende de ellos, avisa antes de crearlo.
  - No levantes Docker desde un worktree: los puertos se repiten y los datos arrancarían vacíos.
