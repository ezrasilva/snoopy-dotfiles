#!/usr/bin/env python3
"""Módulo Waybar para integração com Android (KDE Connect + ADB/scrcpy)."""
import json
import shutil
import subprocess


def run(cmd, timeout=3):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip()
    except Exception:
        return 1, ""


def dbus_prop(dev_id, iface, prop):
    rc, out = run([
        "gdbus", "call", "--session",
        "--dest", "org.kde.kdeconnect",
        "--object-path", f"/modules/kdeconnect/devices/{dev_id}/battery",
        "--method", "org.freedesktop.DBus.Properties.Get",
        iface, prop
    ])
    if rc != 0:
        return None
    # Ex: (<int32 85>,) ou (<true>,)
    out = out.strip("() ,")
    if "true" in out.lower():
        return True
    if "false" in out.lower():
        return False
    for tok in out.replace(">", " ").replace("<", " ").split():
        if tok.lstrip("-").isdigit():
            return int(tok)
    return None


def main():
    has_kde = shutil.which("kdeconnect-cli") is not None
    has_adb = shutil.which("adb") is not None

    adb_devs = []
    if has_adb:
        rc, out = run(["adb", "devices"])
        if rc == 0:
            for line in out.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 2 and parts[1] == "device":
                    adb_devs.append(parts[0])

    if not has_kde and not adb_devs:
        print(json.dumps({
            "text": "󰄜",
            "class": "disconnected",
            "tooltip": "KDE Connect não instalado\nClique para abrir o menu do celular"
        }))
        return

    # Verifica dispositivos KDE Connect conectados
    dev_id, dev_name = None, None
    if has_kde:
        rc, out = run(["kdeconnect-cli", "-a", "--id-name-only"])
        if rc == 0 and out:
            first = out.splitlines()[0].strip()
            if " " in first:
                dev_id, dev_name = first.split(" ", 1)
            elif first:
                dev_id, dev_name = first, "Android"

    if dev_id:
        charge = dbus_prop(dev_id, "org.kde.kdeconnect.device.battery", "charge")
        charging = dbus_prop(dev_id, "org.kde.kdeconnect.device.battery", "isCharging")

        icon = "󰄜"
        if charging:
            bat_icon = "󰂄"
        elif isinstance(charge, int) and charge >= 0:
            icons = ["󰁺", "󰁻", "󰁼", "󰁽", "󰁾", "󰁿", "󰂀", "󰂁", "󰂂", "󰁹"]
            bat_icon = icons[min(max(charge // 10, 0), 9)]
        else:
            bat_icon = ""

        if isinstance(charge, int) and charge >= 0:
            text = f"{icon} {charge}%"
            bat_str = f"{bat_icon} Bateria: {charge}% ({'carregando' if charging else 'descarregando'})"
        else:
            text = f"{icon}"
            bat_str = "Conectado via KDE Connect"

        cls = "charging" if charging else ("low" if isinstance(charge, int) and 0 <= charge <= 20 else "connected")
        adb_str = f"\n󰘊 ADB/scrcpy pronto ({adb_devs[0]})" if adb_devs else ""
        tooltip = (
            f"<b>󰄜  {dev_name}</b>\n"
            f"{bat_str}{adb_str}\n\n"
            f"<small>Clique esq.: Menu do celular\n"
            f"Clique dir.: Espelhar tela (scrcpy)\n"
            f"Clique meio: Tocar celular</small>"
        )
        print(json.dumps({"text": text, "class": cls, "tooltip": tooltip}))
        return

    if adb_devs:
        tooltip = (
            f"<b>󰄜  Android via USB/ADB ({adb_devs[0]})</b>\n"
            f"Pronto para espelhar com scrcpy\n\n"
            f"<small>Clique esq.: Menu do celular\n"
            f"Clique dir.: Espelhar tela (scrcpy)</small>"
        )
        print(json.dumps({"text": "󰄜 USB", "class": "connected", "tooltip": tooltip}))
        return

    # Nenhum conectado no momento
    paired = 0
    if has_kde:
        rc, out = run(["kdeconnect-cli", "-l", "--id-name-only"])
        if rc == 0 and out:
            paired = len([l for l in out.splitlines() if l.strip()])

    sub = f"{paired} pareado(s) (offline)" if paired else "Nenhum aparelho pareado"
    tooltip = (
        f"<b>󰄜  Celular desconectado</b>\n"
        f"{sub}\n\n"
        f"<small>Clique para parear ou abrir o menu</small>"
    )
    print(json.dumps({"text": "󰄜", "class": "disconnected", "tooltip": tooltip}))


if __name__ == "__main__":
    main()
