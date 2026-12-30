#!/bin/bash
# Funções comuns dos menus do wofi (Wi-Fi/rede, Bluetooth, telas).
# rice completo: 1ª linha do hyprland.lua; no end-4: ~/.local/state/snoopy-theme (day|night)
current_theme() {
  local t m
  t=$(grep -o 'snoopy-[a-z]*' "$HOME/.config/hypr/hyprland.lua" 2>/dev/null | head -1)
  if [ -z "$t" ]; then
    m=$(cat "${XDG_STATE_HOME:-$HOME/.local/state}/snoopy-theme" 2>/dev/null)
    t="snoopy-${m:-day}"
  fi
  echo "$t"
}

# menu <prompt> [altura] [args extras do wofi]  — lê as opções do stdin, imprime a escolhida
menu() {
  local prompt="$1" height="${2:-360}"; shift 2 2>/dev/null || shift $#
  wofi --dmenu -i --cache-file /dev/null --hide-scroll \
    --style "$HOME/.config/wofi/themes/$(current_theme || echo snoopy-day).css" \
    --prompt "$prompt" --width 420 --height "$height" \
    --location top_right --xoffset -12 --yoffset 56 "$@"
}

# pick <prompt> <nº de linhas> [args extras]  — como menu, mas aceita markup pango
# e imprime o ÍNDICE (0-based) da linha escolhida, não o texto. Altura se ajusta ao nº de linhas.
pick() {
  local prompt="$1" n="$2" h; shift 2
  h=$(( 130 + n * 50 )); [ "$h" -gt 620 ] && h=620
  wofi --dmenu -m -i --cache-file /dev/null --hide-scroll -D dmenu-print_line_num=true \
    --style "$HOME/.config/wofi/themes/$(current_theme || echo snoopy-day).css" \
    --prompt "$prompt" --width 480 --height "$h" \
    --location top_right --xoffset -12 --yoffset 56 "$@"
}

# Texto secundário: a mesma cor do tema, só mais apagada (funciona em linha selecionada ou não, claro ou escuro)
dim() { printf '<span alpha="75%%">%s</span>' "$1"; }
bold() { printf '<b>%s</b>' "$1"; }
# Escapa &, < e > para uso em markup
esc() { local s="$1"; s="${s//&/&amp;}"; s="${s//</&lt;}"; s="${s//>/&gt;}"; printf '%s' "$s"; }
# Corta em N colunas (com …) e preenche com espaços até N — alinha colunas na fonte monoespaçada
fit() { local s="$1" n="$2"; [ "${#s}" -gt "$n" ] && s="${s:0:n-1}…"; printf '%-*s' "$n" "$s"; }

note() { notify-send -a Snoopy "$1" "$2"; }
