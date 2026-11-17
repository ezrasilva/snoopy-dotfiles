#!/bin/bash
# Menu de Bluetooth: liga/desliga, procura, pareia, conecta, desconecta e esquece dispositivos.
# Ordem da lista: conectados → pareados → encontrados (novos).
. "$(dirname "$0")/lib.sh"
command -v bluetoothctl >/dev/null || { note "Bluetooth" "bluetoothctl não encontrado"; exit 1; }

IC_ON="󰂯"; IC_OFF="󰂲"; IC_REFRESH="󰑐"; IC_FORGET=$'\U000F01B4'; OK="✔"

# ícone conforme o tipo (campo "Icon:" do bluetoothctl)
icon_for() {
  case "$1" in
    audio-headset|audio-headphones) printf '\U000F02CB' ;;   # fone
    audio-card|audio-speaker)       printf '\U000F04C3' ;;   # caixa de som
    input-mouse)                    printf '\U000F037D' ;;
    input-keyboard)                 printf '\U000F030C' ;;
    input-gaming)                   printf '\U000F0297' ;;
    phone)                          printf '\U000F03F2' ;;
    computer)                       printf '\U000F01C4' ;;
    *)                              printf '%s' "$IC_ON" ;;
  esac
}

if ! bluetoothctl show | grep -q "Powered: yes"; then
  idx=$(printf '%s  Bluetooth desligado — ligar\n' "$IC_OFF" | pick "Bluetooth" 1) || exit 0
  [[ "$idx" =~ ^[0-9]+$ ]] || exit 0
  rfkill unblock bluetooth 2>/dev/null
  bluetoothctl power on >/dev/null && note "Bluetooth" "Ligado"
  exit 0
fi

# Coleta os dispositivos em 3 grupos (linha formatada \t mac \t nome \t estado)
conn_l=(); pair_l=(); new_l=()
while read -r _ mac name; do
  [ -z "$mac" ] && continue
  [[ "$name" =~ ^([0-9A-Fa-f]{2}[-:]){5}[0-9A-Fa-f]{2}$ ]] && continue   # sem nome (só o endereço): ignora
  info=$(bluetoothctl info "$mac")
  icon=$(icon_for "$(sed -n 's/^\s*Icon: //p' <<<"$info")")
  cell="$(bold "$(esc "$(fit "$name" 24)")")"
  if grep -q "Connected: yes" <<<"$info"; then
    bat=$(sed -n 's/.*Battery Percentage: .*(\([0-9]*\)).*/\1/p' <<<"$info")
    right="conectado"; [ -n "$bat" ] && right="bateria ${bat}%"
    conn_l+=("$OK $icon  $cell $(dim "$right")"$'\t'"$mac"$'\t'"$name"$'\t'connected)
  elif grep -q "Paired: yes" <<<"$info"; then
    pair_l+=("   $icon  $(esc "$(fit "$name" 24)") $(dim "pareado")"$'\t'"$mac"$'\t'"$name"$'\t'paired)
  else
    new_l+=("   $IC_OFF  $(dim "$(esc "$(fit "$name" 24)") novo")"$'\t'"$mac"$'\t'"$name"$'\t'new)
  fi
done < <(bluetoothctl devices)

rows=(); ACT=()
for l in "${conn_l[@]}" "${pair_l[@]}" "${new_l[@]}"; do
  [ -z "$l" ] && continue
  IFS=$'\t' read -r text mac name st <<<"$l"
  rows+=("$text"); ACT+=("$st|$mac|$name")
done
[ "${#rows[@]}" -gt 0 ] && { rows+=("$(dim "─────────────────────────────────────")"); ACT+=("none"); }
rows+=("$IC_REFRESH  Procurar dispositivos"); ACT+=("scan")
[ "${#pair_l[@]}" -gt 0 ] || [ "${#conn_l[@]}" -gt 0 ] && { rows+=("$IC_FORGET  Esquecer dispositivo…"); ACT+=("forget"); }
rows+=("$IC_OFF  Desligar Bluetooth"); ACT+=("off")

idx=$(printf '%s\n' "${rows[@]}" | pick "Bluetooth" "${#rows[@]}") || exit 0
[[ "$idx" =~ ^[0-9]+$ ]] || exit 0
IFS='|' read -r kind mac name <<<"${ACT[$idx]}"

case "$kind" in
  none) exit 0 ;;
  off) bluetoothctl power off >/dev/null; note "Bluetooth" "Desligado"; exit 0 ;;
  scan)
      note "Bluetooth" "Procurando por 8 segundos…"
      bluetoothctl --timeout 8 scan on >/dev/null 2>&1
      exec "$0" ;;
  forget)
      frows=(); fmac=(); fname=()
      for l in "${conn_l[@]}" "${pair_l[@]}"; do
        [ -z "$l" ] && continue
        IFS=$'\t' read -r _ m n _ <<<"$l"
        frows+=("$IC_FORGET  $(esc "$n")"); fmac+=("$m"); fname+=("$n")
      done
      fi=$(printf '%s\n' "${frows[@]}" | pick "Esquecer" "${#frows[@]}") || exit 0
      [[ "$fi" =~ ^[0-9]+$ ]] || exit 0
      bluetoothctl remove "${fmac[$fi]}" >/dev/null 2>&1 && note "Bluetooth" "${fname[$fi]} removido"
      exit 0 ;;
  connected) bluetoothctl disconnect "$mac" >/dev/null && note "Bluetooth" "Desconectado de $name" ;;
  paired)    if timeout 15 bluetoothctl connect "$mac" >/dev/null 2>&1; then note "Bluetooth" "Conectado a $name"
             else note "Bluetooth" "Falha ao conectar a $name"; fi ;;
  new)       note "Bluetooth" "Pareando com $name…"
             if timeout 30 bluetoothctl pair "$mac" >/dev/null 2>&1; then
               bluetoothctl trust "$mac" >/dev/null 2>&1
               timeout 15 bluetoothctl connect "$mac" >/dev/null 2>&1 && note "Bluetooth" "Conectado a $name" \
                 || note "Bluetooth" "Pareado, mas não conectou"
             else note "Bluetooth" "Falha ao parear com $name (coloque-o em modo de pareamento)"; fi ;;
esac
