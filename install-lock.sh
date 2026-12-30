#!/bin/bash
# Instala a tela de bloqueio (hyprlock) ou, com --sddm, a tela de login.
# Uso: ./install-lock.sh [--sddm] [--dry-run]
set -e
REPO="$(cd "$(dirname "$0")" && pwd)"
STAMP=$(date +%Y%m%d-%H%M%S)
DRY=0; SDDM=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --sddm) SDDM=1 ;;
    *) echo "uso: $0 [--sddm] [--dry-run]" >&2; exit 1 ;;
  esac
done
run() { if [ $DRY = 1 ]; then echo "[dry] $*"; else "$@"; fi; }

if [ $SDDM = 0 ]; then
  H="${XDG_CONFIG_HOME:-$HOME/.config}/hypr"
  run mkdir -p "$H/colors"
  for f in hyprlock.conf colors/snoopy-day.conf colors/snoopy-night.conf; do
    [ "$REPO/hypr/$f" -ef "$H/$f" ] && { echo "ok: $f"; continue; }
    [ -e "$H/$f" ] && run cp "$H/$f" "$H/$f.bak-$STAMP"
    run cp "$REPO/hypr/$f" "$H/$f"
  done
  echo "Pronto. Teste com: hyprlock"
  exit 0
fi

BG="${SNOOPY_BG:-$HOME/Pictures/snoopy-day.png}"
AVATAR="${SNOOPY_AVATAR:-$BG}"
DEST=/usr/share/sddm/themes/snoopy
CONF=/etc/sddm.conf.d/theme.conf
command -v magick >/dev/null || { echo "faltando: imagemagick" >&2; exit 1; }
for f in "$BG" "$AVATAR"; do [ -f "$f" ] || { echo "faltando: $f (veja o README)" >&2; exit 1; }; done

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
magick "$BG" "$TMP/background.jpg"
magick "$AVATAR" -resize '480x480^' -gravity center -extent 480x480 "$TMP/avatar.jpg"

[ -d "$DEST" ] && run sudo cp -a "$DEST" "$DEST.bak-$STAMP"
run sudo install -d "$DEST/assets" /etc/sddm.conf.d
run sudo install -m644 "$REPO"/sddm/snoopy/{Main.qml,BlurredCard.qml,metadata.desktop,theme.conf} "$DEST/"
run sudo install -m644 "$TMP/background.jpg" "$TMP/avatar.jpg" "$DEST/assets/"
[ -f "$CONF" ] && run sudo cp "$CONF" "$CONF.bak-$STAMP"
printf '[Theme]\nCurrent=snoopy\n' > "$TMP/theme.conf"
run sudo install -m644 "$TMP/theme.conf" "$CONF"
echo "Pronto. Prévia: sddm-greeter-qt6 --test-mode --theme $DEST"
