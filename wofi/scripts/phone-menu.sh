#!/bin/bash
# Menu Wofi de integração com o celular Android (KDE Connect + scrcpy + ADB).
. "$(dirname "$0")/lib.sh"

IC_PHONE="󰄜"
IC_RING="󰂞"
IC_SEND="󰁦"
IC_CLIP="󰅍"
IC_MIRROR="󰍹"
IC_WIFI="󰖩"
IC_REFRESH="󰑐"
IC_PAIR="󰌘"
IC_APP="󰒓"

# Garante que o daemon do KDE Connect está rodando se instalado
if [ -x /usr/lib/kdeconnectd ] && ! pgrep -x kdeconnectd >/dev/null 2>&1; then
  /usr/lib/kdeconnectd >/dev/null 2>&1 &
  sleep 0.5
fi

# Ações diretas por argumento (usadas pelos cliques da Waybar)
case "$1" in
  mirror)
    if ! command -v scrcpy >/dev/null 2>&1; then
      note "Celular" "scrcpy não está instalado (sudo pacman -S scrcpy)"
      exit 1
    fi
    if ! adb devices 2>/dev/null | awk 'NR>1 && $2=="device"{found=1} END{exit !found}'; then
      note "Espelhamento (scrcpy)" "Conecte o celular via USB com Depuração USB ativa (ou ADB Wi-Fi)"
      exit 1
    fi
    note "Celular" "Iniciando espelhamento de tela (scrcpy)…"
    setsid scrcpy --window-title="Snoopy Phone" --stay-awake >/dev/null 2>&1 &
    exit 0
    ;;
  ring)
    dev_id=$(kdeconnect-cli -a --id-only 2>/dev/null | head -1)
    if [ -n "$dev_id" ]; then
      kdeconnect-cli -d "$dev_id" --ring >/dev/null 2>&1 && note "Celular" "Tocando seu celular! 󰂞"
    else
      note "Celular" "Nenhum celular conectado ao KDE Connect"
    fi
    exit 0
    ;;
esac

if ! command -v kdeconnect-cli >/dev/null 2>&1 && ! command -v scrcpy >/dev/null 2>&1; then
  idx=$(printf '%s  Instalar kdeconnect e scrcpy\n' "$IC_PHONE" | pick "Celular" 1) || exit 0
  [[ "$idx" =~ ^[0-9]+$ ]] || exit 0
  kitty --title "Instalando integração com celular" -e sh -c 'sudo pacman -S --needed kdeconnect scrcpy sshfs; echo "Pronto! Pressione Enter."; read -r'
  exit 0
fi

# Lista dispositivos KDE Connect ativos
dev_line=$(kdeconnect-cli -a --id-name-only 2>/dev/null | head -1)
dev_id="${dev_line%% *}"
dev_name="${dev_line#* }"

# Verifica ADB
adb_dev=$(adb devices 2>/dev/null | awk 'NR>1 && $2=="device"{print $1; exit}')

rows=(); ACT=()

if [ -n "$dev_id" ]; then
  bat=$(gdbus call --session --dest org.kde.kdeconnect \
    --object-path "/modules/kdeconnect/devices/$dev_id/battery" \
    --method org.freedesktop.DBus.Properties.Get \
    org.kde.kdeconnect.device.battery charge 2>/dev/null | grep -oE '[0-9]+' | head -1)
  bat_txt="conectado"; [ -n "$bat" ] && bat_txt="bateria ${bat}%"
  rows+=("✔ $IC_PHONE  $(bold "$(esc "$(fit "$dev_name" 22)")") $(dim "$bat_txt")"); ACT+=("noop")
  rows+=("$IC_RING  Tocar celular $(dim "(achar aparelho)")"); ACT+=("ring|$dev_id|$dev_name")
  rows+=("$IC_SEND  Enviar arquivo para o celular…"); ACT+=("send|$dev_id|$dev_name")
  rows+=("$IC_CLIP  Enviar área de transferência"); ACT+=("clip|$dev_id|$dev_name")
  rows+=("$IC_PHONE  Montar pastas do celular (SFTP)"); ACT+=("browse|$dev_id|$dev_name")
else
  rows+=("$IC_PHONE  $(dim "Nenhum celular ativo no KDE Connect")"); ACT+=("noop")
  # Lista pareados ou disponíveis para parear
  while read -r line; do
    [ -z "$line" ] && continue
    pid="${line%% *}"
    pname="${line#* }"
    rows+=("   $IC_PAIR  Parear / Conectar $(bold "$(esc "$pname")")"); ACT+=("pair|$pid|$pname")
  done < <(kdeconnect-cli -l --id-name-only 2>/dev/null)
fi

rows+=("$(dim "─────────────────────────────────────")"); ACT+=("noop")

if [ -n "$adb_dev" ]; then
  rows+=("$IC_MIRROR  Espelhar tela do celular $(dim "(scrcpy · $adb_dev)")"); ACT+=("scrcpy")
  if [[ "$adb_dev" != *:* ]]; then
    rows+=("$IC_WIFI  Ativar espelhamento sem fio $(dim "(ADB TCP/IP)")"); ACT+=("adb_wifi")
  fi
else
  rows+=("$IC_MIRROR  Espelhar tela $(dim "(scrcpy · conecte via USB)")"); ACT+=("scrcpy")
fi

rows+=("$IC_REFRESH  Atualizar / procurar na rede"); ACT+=("refresh")
rows+=("$IC_APP  Abrir configurações do KDE Connect"); ACT+=("app")

idx=$(printf '%s\n' "${rows[@]}" | pick "Celular" "${#rows[@]}") || exit 0
[[ "$idx" =~ ^[0-9]+$ ]] || exit 0
IFS='|' read -r kind target tname <<<"${ACT[$idx]}"

case "$kind" in
  noop) exit 0 ;;
  ring)
    kdeconnect-cli -d "$target" --ring >/dev/null 2>&1 && note "Celular" "Tocando $tname…"
    ;;
  send)
    file=""
    if command -v kdialog >/dev/null 2>&1; then
      file=$(kdialog --title "Enviar arquivo para $tname" --getopenfilename "$HOME" 2>/dev/null)
    elif command -v zenity >/dev/null 2>&1; then
      file=$(zenity --file-selection --title="Enviar arquivo para $tname" 2>/dev/null)
    else
      file=$(find "$HOME/Downloads" "$HOME/Pictures" "$HOME" -maxdepth 2 -type f 2>/dev/null | menu "Arquivo para enviar" 420)
    fi
    if [ -n "$file" ] && [ -f "$file" ]; then
      note "Celular" "Enviando $(basename "$file") para $tname…"
      kdeconnect-cli -d "$target" --share "$file" >/dev/null 2>&1 && note "Celular" "Arquivo enviado!"
    fi
    ;;
  clip)
    txt=$(wl-paste 2>/dev/null)
    if [ -z "$txt" ]; then
      note "Celular" "A área de transferência está vazia"
      exit 0
    fi
    tmp="${XDG_RUNTIME_DIR:-/tmp}/snoopy-clip.txt"
    printf '%s' "$txt" > "$tmp"
    kdeconnect-cli -d "$target" --share-text "$txt" >/dev/null 2>&1
    note "Celular" "Texto enviado para $tname"
    ;;
  browse)
    qdbus6 org.kde.kdeconnect "/modules/kdeconnect/devices/$target/sftp" org.kde.kdeconnect.device.sftp.mountAndWait >/dev/null 2>&1 || \
      gdbus call --session --dest org.kde.kdeconnect --object-path "/modules/kdeconnect/devices/$target/sftp" --method org.kde.kdeconnect.device.sftp.mountAndWait >/dev/null 2>&1
    mp=$(gdbus call --session --dest org.kde.kdeconnect --object-path "/modules/kdeconnect/devices/$target/sftp" --method org.kde.kdeconnect.device.sftp.mountPoint 2>/dev/null | sed -n "s/.*'\(.*\)'.*/\1/p")
    if [ -n "$mp" ] && [ -d "$mp" ]; then
      xdg-open "$mp" >/dev/null 2>&1 &
      note "Celular" "Pastas abertas em $mp"
    else
      note "Celular" "Ative a permissão de Sistema de Arquivos no app KDE Connect do celular"
    fi
    ;;
  pair)
    note "Celular" "Enviando pedido de pareamento para $tname (aceite no celular)…"
    kdeconnect-cli -d "$target" --pair >/dev/null 2>&1
    ;;
  scrcpy)
    exec "$0" mirror
    ;;
  adb_wifi)
    ip=$(adb shell ip route 2>/dev/null | awk '/wlan0/{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}' | head -1)
    if [ -z "$ip" ]; then
      note "ADB Sem Fio" "Não foi possível detectar o IP Wi-Fi do celular"
      exit 1
    fi
    adb tcpip 5555 >/dev/null 2>&1
    sleep 1
    if adb connect "$ip:5555" 2>/dev/null | grep -q "connected"; then
      note "ADB Sem Fio" "Conectado a $ip:5555! Já pode desconectar o cabo USB."
    else
      note "ADB Sem Fio" "Falha ao conectar a $ip:5555"
    fi
    ;;
  refresh)
    kdeconnect-cli --refresh >/dev/null 2>&1
    sleep 1
    exec "$0"
    ;;
  app)
    if command -v kdeconnect-app >/dev/null 2>&1; then
      setsid kdeconnect-app >/dev/null 2>&1 &
    elif command -v snoopy-settings >/dev/null 2>&1; then
      setsid snoopy-settings --page phone >/dev/null 2>&1 &
    fi
    ;;
esac
