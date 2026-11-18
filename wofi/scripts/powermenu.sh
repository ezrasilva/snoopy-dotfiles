#!/bin/bash
# Tela de desligar: cartões grandes (wlogout) — Bloquear, Sair, Suspender, Reiniciar, Desligar.
# Uso: powermenu.sh [snoopy-night|snoopy-day]   (chamar de novo com ela aberta fecha)
# Atalhos dentro dela: l e u r s · Esc fecha.
pkill -x wlogout && exit 0
. "$(dirname "$0")/lib.sh"
theme="${1:-$(current_theme)}"; theme="${theme#snoopy-}"; [ "$theme" = day ] || theme=night
dir="$(dirname "$(readlink -f "$0")")/../../wlogout"

# centraliza a fileira de cartões na tela focada (tamanhos em px lógicos)
read -r W H < <(hyprctl monitors -j | jq -r '[.[] | select(.focused)][0] | "\((.width / .scale) | floor) \((.height / .scale) | floor)"')
card=170; gap=22
mx=$(( (W - (5 * card + 4 * gap)) / 2 )); my=$(( (H - card) / 2 ))
exec wlogout -p layer-shell -n -l "$dir/layout" -C "$dir/style-$theme.css" \
  -b 5 -c "$gap" -r 0 -L "$mx" -R "$mx" -T "$my" -B "$my"
