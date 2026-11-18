#!/bin/bash
# Teclas Fn: volume, mudo, microfone e brilho, com OSD (cartão arredondado, snoopy-osd.py).
# Uso: osd.sh volume up|down|mute | mic mute | brightness up|down
# Se o OSD não puder subir, cai no aviso do dunst.
DIR="$(dirname "$(readlink -f "$0")")"
FIFO="${XDG_RUNTIME_DIR:-/tmp}/snoopy-osd.fifo"

tag() { notify-send -a Snoopy -t 1200 -h string:x-dunst-stack-tag:osd "$@"; }

# send <json>: garante o daemon vivo (inicia sob demanda) e escreve no FIFO
send() {
  # o daemon segura um flock em snoopy-osd.lock; se o lock está livre, ele não está rodando
  if flock -n "${XDG_RUNTIME_DIR:-/tmp}/snoopy-osd.lock" true 2>/dev/null; then
    setsid python3 "$DIR/snoopy-osd.py" >/dev/null 2>&1 &
    for _ in $(seq 1 30); do [ -p "$FIFO" ] && ! flock -n "${XDG_RUNTIME_DIR:-/tmp}/snoopy-osd.lock" true 2>/dev/null && break; sleep 0.1; done
  fi
  [ -p "$FIFO" ] && timeout 1 sh -c 'printf "%s\n" "$1" > "$2"' _ "$1" "$FIFO"
}

case "$1:$2" in
  volume:up)   wpctl set-mute @DEFAULT_AUDIO_SINK@ 0; wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+ ;;
  volume:down) wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%- ;;
  volume:mute) wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle ;;
  mic:mute)    wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle
               if wpctl get-volume @DEFAULT_AUDIO_SOURCE@ | grep -q MUTED; then m=true; else m=false; fi
               send "{\"k\":\"mic\",\"m\":$m}" || { [ $m = true ] && tag "󰍭  Microfone mudo" || tag "󰍬  Microfone ligado"; }
               exit 0 ;;
  brightness:up)   brightnessctl -q set 5%+ ;;
  brightness:down) brightnessctl -q set 5%- ;;
  *) exit 1 ;;
esac
case "$1" in
  volume)
    out=$(wpctl get-volume @DEFAULT_AUDIO_SINK@); v=$(awk '{printf "%d", $2*100}' <<<"$out")
    if grep -q MUTED <<<"$out"; then m=true; else m=false; fi
    send "{\"k\":\"volume\",\"v\":$v,\"m\":$m}" || {
      [ $m = true ] && tag "󰝟  Mudo" -h int:value:0 || tag "󰕾  Volume $v%" -h int:value:"$v"; } ;;
  brightness)
    cur=$(brightnessctl get); max=$(brightnessctl max); p=$((cur * 100 / max))
    send "{\"k\":\"brightness\",\"v\":$p}" || tag "󰃠  Brilho $p%" -h int:value:"$p" ;;
esac
