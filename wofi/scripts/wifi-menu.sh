#!/bin/bash
# Menu de rede: cabo (ethernet) + Wi-Fi. Mostra o estado de cada interface, conecta/desconecta,
# lista redes Wi-Fi (pede a senha numa caixa mascarada) e liga/desliga o rádio.
. "$(dirname "$0")/lib.sh"
command -v nmcli >/dev/null || { note "Rede" "nmcli não encontrado"; exit 1; }

IC_ETH=$'\U000F0200'; IC_ON="󰖩"; IC_OFF="󰖪"; IC_REFRESH="󰑐"; LOCK="󰌾"; OK="✔"

rows=(); ACT=(); SEC=()
add() { rows+=("$1"); ACT+=("$2"); SEC+=("$3"); }   # add <texto> <ação> [segurança]

default_dev=$(ip route show default 2>/dev/null | awk '{for(i=1;i<NF;i++) if($i=="dev"){print $(i+1); exit}}')
wifi_dev=$(nmcli -t -f DEVICE,TYPE device | awk -F: '$2=="wifi"{print $1; exit}')

# ---- Cabo -------------------------------------------------------------------
# Só interfaces físicas (têm /sys/class/net/<if>/device): ignora veth, bridges, docker etc.
while IFS=: read -r dev type state _; do
  [ "$type" = ethernet ] && [ -e "/sys/class/net/$dev/device" ] || continue
  case "$state" in
    connected*)
      ip=$(nmcli -g IP4.ADDRESS device show "$dev" 2>/dev/null | head -1); ip="${ip%%/*}"
      sp=$(cat "/sys/class/net/$dev/speed" 2>/dev/null)
      info="$ip"; [ -z "$info" ] && info="sem IP"
      [[ "$sp" =~ ^[0-9]+$ ]] && [ "$sp" -gt 0 ] && info+=" · $(awk -v s="$sp" 'BEGIN{ if (s>=1000) printf "%g Gbps", s/1000; else printf "%d Mbps", s }')"
      [ "$dev" = "$default_dev" ] && info+=" · em uso"
      add "$OK $IC_ETH  $(bold "$(fit "Cabo" 7)")$(dim "$(esc "$info")")" "eth-down|$dev" ;;
    connecting*)
      add "   $IC_ETH  $(fit "Cabo" 7)$(dim "conectando…")" "none" ;;
    disconnected)
      if [ "$(cat "/sys/class/net/$dev/carrier" 2>/dev/null)" = 1 ]; then
        add "   $IC_ETH  $(fit "Cabo" 7)$(dim "cabo ligado · conectar")" "eth-up|$dev"
      else
        add "   $IC_ETH  $(fit "Cabo" 7)$(dim "desconectado")" "none"
      fi ;;
    *)  add "   $IC_ETH  $(fit "Cabo" 7)$(dim "sem cabo")" "none" ;;
  esac
done < <(nmcli -t -f DEVICE,TYPE,STATE device)

# ---- Wi-Fi ------------------------------------------------------------------
if [ -n "$wifi_dev" ]; then
  if [ "$(nmcli radio wifi)" != "enabled" ]; then
    add "$IC_OFF  Wi-Fi desligado — ligar" "wifi-on"
  else
    nmcli device wifi rescan >/dev/null 2>&1 &
    [ "${#rows[@]}" -gt 0 ] && add "$(dim "─────────────────────────────────────")" "none"
    declare -A SEEN
    # IN-USE:SIGNAL:SECURITY:SSID (-t escapa ':' como '\:'; só o SSID pode ter ':' e ele é o último campo)
    while IFS= read -r row; do
      inuse="${row%%:*}"; rest="${row#*:}"
      signal="${rest%%:*}"; rest="${rest#*:}"
      sec="${rest%%:*}"; ssid="${rest#*:}"; ssid="${ssid//\\:/:}"
      [ -z "$ssid" ] && continue
      [ -n "${SEEN[$ssid]+x}" ] && continue            # remove duplicadas (várias APs)
      SEEN[$ssid]=1
      if   [ "$signal" -ge 75 ]; then bars="󰤨"; elif [ "$signal" -ge 50 ]; then bars="󰤥"
      elif [ "$signal" -ge 25 ]; then bars="󰤢"; else bars="󰤟"; fi
      lock="  "; [ -n "$sec" ] && lock="$LOCK "
      name="$(esc "$(fit "$ssid" 24)")"
      tail="$(dim "$lock$(printf '%3s%%' "$signal")")"
      if [ "$inuse" = "*" ]; then
        add "$OK $bars  $(bold "$name") $tail" "wifi-down|$ssid" "$sec"
      else
        add "   $bars  $name $tail" "wifi|$ssid" "$sec"
      fi
    done < <(nmcli -t -f IN-USE,SIGNAL,SECURITY,SSID device wifi list --rescan no | sort -t: -k2 -nr)
    add "$(dim "─────────────────────────────────────")" "none"
    add "$IC_REFRESH  Atualizar lista" "refresh"
    add "$IC_OFF  Desligar Wi-Fi" "wifi-off"
  fi
fi

[ "${#rows[@]}" -eq 0 ] && { note "Rede" "Nenhuma interface de rede encontrada"; exit 0; }

idx=$(printf '%s\n' "${rows[@]}" | pick "Rede" "${#rows[@]}") || exit 0
[[ "$idx" =~ ^[0-9]+$ ]] || exit 0
act="${ACT[$idx]}"; kind="${act%%|*}"; arg="${act#*|}"; sec="${SEC[$idx]}"

case "$kind" in
  none) exit 0 ;;
  refresh) exec "$0" ;;
  wifi-on)  nmcli radio wifi on && note "Wi-Fi" "Ligado"; exit 0 ;;
  wifi-off) nmcli radio wifi off && note "Wi-Fi" "Desligado"; exit 0 ;;
  eth-down) nmcli device disconnect "$arg" >/dev/null 2>&1 && note "Cabo" "Desconectado ($arg)"; exit 0 ;;
  eth-up)   if nmcli device connect "$arg" >/dev/null 2>&1; then note "Cabo" "Conectado ($arg)"
            else note "Cabo" "Falha ao conectar ($arg)"; fi; exit 0 ;;
  wifi-down) nmcli device disconnect "$wifi_dev" >/dev/null 2>&1 && note "Wi-Fi" "Desconectado de $arg"; exit 0 ;;
esac

# kind = wifi → conectar a $arg
ssid="$arg"
if nmcli -t -f NAME connection show | grep -qxF "$ssid"; then   # rede salva: usa a senha guardada
  nmcli connection up id "$ssid" >/dev/null 2>&1 && { note "Wi-Fi" "Conectado a $ssid"; exit 0; }
fi

if [ -n "$sec" ]; then
  pass=$(printf '' | menu "Senha de $ssid" 100 --password) || exit 0
  [ -z "$pass" ] && exit 0
  printf '%s\n' "$pass" | nmcli --ask device wifi connect "$ssid" >/dev/null 2>&1
else
  nmcli device wifi connect "$ssid" >/dev/null 2>&1
fi
if [ $? -eq 0 ]; then note "Wi-Fi" "Conectado a $ssid"
else nmcli connection delete id "$ssid" >/dev/null 2>&1; note "Wi-Fi" "Falha ao conectar a $ssid (senha incorreta?)"; fi
