#!/bin/bash
# Estado de um botão de workspace para o waybar (custom/wsN). Uso: ws.sh <N>
# Imprime JSON {text, class, tooltip}; classe: active | occupied | empty.
# Workspaces > 5 só aparecem quando estão ativos ou têm janelas (texto vazio esconde o módulo).
n="$1"
act=$(hyprctl activeworkspace -j 2>/dev/null | jq -r '.id')
win=$(hyprctl workspaces -j 2>/dev/null | jq -r --argjson n "$n" '[.[] | select(.id == $n) | .windows][0] // 0')
win=${win:-0}
if   [ "$n" = "$act" ]; then cls=active
elif [ "$win" -gt 0 ];  then cls=occupied
else cls=empty; fi
if [ "$n" -gt 5 ] && [ "$cls" = empty ]; then echo '{"text":"","class":"empty"}'; exit 0; fi
tip="Workspace $n"
[ "$win" -gt 0 ] && tip+=" · $win janela(s)"
printf '{"text":"%s","class":"%s","tooltip":"%s"}\n' "$n" "$cls" "$tip"
