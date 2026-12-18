#!/usr/bin/env bash
# Hook PreToolUse (Bash) de Claude Code: bloquea comandos que coinciden con algún
# patrón de comandos-prohibidos.txt (expresiones regulares extendidas, sin distinguir mayúsculas).
# Salida 2 = la herramienta no se ejecuta y el mensaje de stderr se le muestra al agente.
set -u

entrada="$(cat)"
dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
patrones="$dir/comandos-prohibidos.txt"
[ -f "$patrones" ] || exit 0

# Extrae tool_input.command del JSON; si no hay python3, analiza la entrada completa.
comando="$(printf '%s' "$entrada" | python3 -c 'import sys, json; print(json.load(sys.stdin).get("tool_input", {}).get("command", ""))' 2>/dev/null)" \
  || comando="$entrada"

while IFS= read -r patron || [ -n "$patron" ]; do
  case "$patron" in ''|\#*) continue ;; esac
  if printf '%s' "$comando" | grep -Eqi -- "$patron"; then
    echo "Comando bloqueado por .claude/hooks/comandos-prohibidos.txt (patrón: $patron). No lo esquives: explica al usuario por qué hace falta y deja que lo ejecute él." >&2
    exit 2
  fi
done < "$patrones"

exit 0
