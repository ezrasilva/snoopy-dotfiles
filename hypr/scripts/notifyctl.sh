#!/bin/sh
# Controle do daemon de notificações do Snoopy: notifyctl.sh toggle|pause|resume|clear|pop|history-clear
call() { gdbus call --session -d org.freedesktop.Notifications -o /org/freedesktop/Notifications \
  -m "org.snoopy.Notify.$1" $2 >/dev/null; }
case "$1" in
  toggle) call TogglePaused ;;
  pause) call SetPaused true ;;
  resume) call SetPaused false ;;
  clear) call CloseAll ;;
  pop) call HistoryPop ;;
  history-clear) call HistoryClear ;;
  *) echo "uso: notifyctl.sh toggle|pause|resume|clear|pop|history-clear" >&2; exit 1 ;;
esac
