#!/bin/bash
# Status de notificações (Dunst) em JSON para a Waybar
WAITING=$(dunstctl count waiting 2>/dev/null || echo 0)
DISPLAYED=$(dunstctl count displayed 2>/dev/null || echo 0)
HISTORY=$(dunstctl count history 2>/dev/null || echo 0)

if dunstctl is-paused 2>/dev/null | grep -q "true"; then
  if [ "$WAITING" -gt 0 ] 2>/dev/null; then
    TEXT="󰂛 $WAITING"
  else
    TEXT="󰂛"
  fi
  TOOLTIP="<b>Não Perturbe ativado</b>\n$WAITING notificação(ões) na fila\n\n<small>Clique esq.: Ativar notificações\nClique dir.: Limpar histórico</small>"
  CLASS="paused"
else
  TEXT="󰂚"
  TOOLTIP="<b>Notificações ativas</b>\n$HISTORY no histórico\n\n<small>Clique esq.: Modo Não Perturbe\nClique dir.: Reabrir última notificação</small>"
  CLASS="active"
fi

printf '{"text":"%s","tooltip":"%s","class":"%s"}\n' "$TEXT" "$TOOLTIP" "$CLASS"
