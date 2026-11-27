#!/bin/sh
# Aplica um tema Snoopy: wallpaper, waybar, kitty e GTK.
# Uso: switch-theme.sh snoopy-day|snoopy-night
# Não apaga nada fora de ~/.config/{waybar,kitty}; partes opcionais só rodam se o app existir.
T="$1"
# o Hyprland pode executar este script mais de uma vez por reload: serializa
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/snoopy-switch-theme.lock"
flock 9
stop() { pkill -x "$1" 2>/dev/null; for _ in 1 2 3 4 5 6 7 8 9 10; do pgrep -x "$1" >/dev/null || return 0; sleep 0.2; done; pkill -9 -x "$1" 2>/dev/null; }
J="$HOME/.config/hypr/themes/$T/$T.json"
[ -f "$J" ] || { echo "tema inválido: $T" >&2; exit 1; }
get() { jq -r "$1" "$J"; }

# No boot este script roda durante o parse da config, ANTES de o Hyprland criar o socket
# Wayland: o processo nasce sem WAYLAND_DISPLAY nem HYPRLAND_INSTANCE_SIGNATURE, então
# hyprctl, waybar e hyprpaper falhavam (tela preta até um `hyprctl reload`, que já tem o
# ambiente). Aqui esperamos o socket/instância aparecerem, exportamos as variáveis e só
# então esperamos o primeiro monitor (até ~40s).
RT="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
for _ in $(seq 1 200); do
  if [ -z "$HYPRLAND_INSTANCE_SIGNATURE" ]; then
    sig=$(ls -t "$RT/hypr" 2>/dev/null | head -1)
    [ -n "$sig" ] && export HYPRLAND_INSTANCE_SIGNATURE="$sig"
  fi
  if [ -z "$WAYLAND_DISPLAY" ]; then
    sock=$(ls "$RT"/wayland-* 2>/dev/null | grep -v '\.lock$' | head -1)
    [ -n "$sock" ] && export WAYLAND_DISPLAY="$(basename "$sock")"
  fi
  [ -n "$WAYLAND_DISPLAY" ] && hyprctl monitors 2>/dev/null | grep -q '^Monitor' && break
  sleep 0.2
done

# inicia um programa e, se morrer logo após subir, tenta de novo (até 5x)
start() {
  n=0
  while [ "$n" -lt 5 ]; do
    "$@" >/dev/null 2>&1 9>&- &
    sleep 1.5
    pgrep -x "$(basename "$1")" >/dev/null && return 0
    n=$((n + 1)); sleep 1
  done
}

# wallpaper
stop hyprpaper; start hyprpaper -c "$HOME/.config/hypr/hyprpaper/$T.conf"

# waybar
stop waybar
start waybar --config "$HOME/.config/waybar/$T/config" --style "$HOME/.config/waybar/$T/style.css"

# kitty (primeira linha é o include da paleta)
if [ -f "$HOME/.config/kitty/kitty.conf" ]; then
  sed -i "1s#.*#include colors/$T.conf#" "$HOME/.config/kitty/kitty.conf"
  pkill -USR1 kitty
fi

# notificações: daemon próprio (snoopy-notify.py, lê o tema do hyprland.lua). O dunst fica só de reserva.
stop dunst
pkill -f '^python3 .*snoopy-notify\.py' 2>/dev/null; sleep 0.3
setsid python3 "$HOME/.config/hypr/scripts/snoopy-notify.py" >/dev/null 2>&1 9>&- &

# OSD de volume/brilho: pré-inicia o daemon (idempotente) para a 1ª tecla não ter atraso
if flock -n "${XDG_RUNTIME_DIR:-/tmp}/snoopy-osd.lock" true 2>/dev/null; then
  setsid python3 "$HOME/.config/hypr/scripts/snoopy-osd.py" >/dev/null 2>&1 9>&- &
fi

# hyprlock (1ª linha importa as cores/wallpaper do tema)
[ -f "$HOME/.config/hypr/hyprlock.conf" ] && sed -i "1s#.*#source = ~/.config/hypr/colors/$T.conf#" "$HOME/.config/hypr/hyprlock.conf"

# GTK / ícones / fonte (opcional)
if command -v gsettings >/dev/null 2>&1; then
  GTK=$(get .gtkTheme); ICON=$(get .iconTheme); FONT=$(get .font)
  gsettings set org.gnome.desktop.interface color-scheme "$(get .colorScheme)"
  gsettings set org.gnome.desktop.interface gtk-theme "$GTK"
  gsettings set org.gnome.desktop.interface icon-theme "$ICON"
  gsettings set org.gnome.desktop.interface font-name "$FONT 11"
fi
