@AGENTS.md

## Específico de Claude Code

- Para tareas medianas o grandes, usa el modo plan antes de editar.
- Trabaja en un solo agente por defecto. Usa subagentes solo para aislar contexto (exploraciones amplias), para tareas paralelas e independientes o para revisar (`reviewer`). No delegues la implementación por defecto.
- Skills del proyecto: `mentor` (explicar, enseñar, comparar alternativas), `spec` (specs para cambios grandes) y `/configurar-agentes` (completar o re-sincronizar esta configuración).
- Comandos de revisión integrados que conviene aprovechar: `/code-review`, `/simplify`, `/security-review`.
- Los comandos destructivos están bloqueados por el hook `.claude/hooks/bloquear-comandos.sh` (patrones en `.claude/hooks/comandos-prohibidos.txt`). Si uno bloquea algo legítimo, explícaselo al usuario en lugar de esquivarlo.
