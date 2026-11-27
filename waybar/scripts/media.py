#!/usr/bin/env python3
"""Módulo de mídia da Waybar: mostra música tocando no PC ou no celular (via KDE Connect / MPRIS)."""
import json
import subprocess


def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
        return r.returncode, r.stdout.strip()
    except Exception:
        return 1, ""


def main():
    rc, status = run(["playerctl", "status"])
    if rc != 0 or status not in ("Playing", "Paused"):
        print(json.dumps({"text": "", "class": "stopped", "tooltip": ""}))
        return

    _, player = run(["playerctl", "metadata", "--format", "{{playerName}}"])
    _, artist = run(["playerctl", "metadata", "--format", "{{artist}}"])
    _, title = run(["playerctl", "metadata", "--format", "{{title}}"])
    _, album = run(["playerctl", "metadata", "--format", "{{album}}"])

    if not title and not artist:
        print(json.dumps({"text": "", "class": "stopped", "tooltip": ""}))
        return

    icons = {
        "spotify": "",
        "firefox": "󰈹",
        "chromium": "",
        "brave": "󰖟",
        "vlc": "󰕼",
        "mpv": "",
        "kdeconnect": "󰄜",
    }
    p_low = (player or "").lower()
    icon = next((v for k, v in icons.items() if k in p_low), "󰎆")
    state_icon = "󰏤 " if status == "Paused" else ""

    label = f"{artist} — {title}" if artist and title else (title or artist)
    if len(label) > 32:
        label = label[:31] + "…"

    text = f"{icon}  {state_icon}{label}"
    tooltip = (
        f"<b>{title or 'Mídia'}</b>\n"
        + (f"󰠃 {artist}\n" if artist else "")
        + (f"󰀥 {album}\n" if album else "")
        + f"󰓃 {player} ({'Tocando' if status == 'Playing' else 'Pausado'})\n\n"
        + "<small>Clique esq.: Play/Pause · Meio: Próxima · Dir.: Anterior\nScroll: Volume</small>"
    )
    cls = "paused" if status == "Paused" else "playing"
    print(json.dumps({"text": text, "class": cls, "tooltip": tooltip}))


if __name__ == "__main__":
    main()
