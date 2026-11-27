#!/bin/bash
# Status das notificações (daemon snoopy-notify) em JSON para a Waybar.
# O daemon grava o estado em $XDG_RUNTIME_DIR/snoopy-notify.status a cada mudança.
F="${XDG_RUNTIME_DIR:-/tmp}/snoopy-notify.status"
if [ -s "$F" ]; then
  cat "$F"; echo
else
  echo '{"text":"󰂚","tooltip":"<b>Notificações</b>\\ndaemon não iniciado","class":"active"}'
fi
