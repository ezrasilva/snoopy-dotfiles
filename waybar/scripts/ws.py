#!/usr/bin/env python3
"""Daemon dos botões de workspace do waybar.

Escuta os eventos do Hyprland (socket2) e, quando o estado de um workspace muda
(ativo / nº de janelas), manda SIGRTMIN+N para o waybar, que reexecuta ws.sh N.
Não imprime nada (é o módulo custom/wsd, que fica oculto). Sai sozinho se o waybar sumir.
"""
import json, os, signal, socket, subprocess

N = 10
EVENTS = ("workspace", "createworkspace", "destroyworkspace", "openwindow",
          "closewindow", "movewindow", "focusedmon")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout


def state():
    try:
        act = json.loads(run(["hyprctl", "activeworkspace", "-j"]))["id"]
        wins = {w["id"]: w["windows"] for w in json.loads(run(["hyprctl", "workspaces", "-j"]))}
    except Exception:
        return None
    return {n: (n == act, wins.get(n, 0)) for n in range(1, N + 1)}


def waybar_pids():
    return [int(p) for p in run(["pgrep", "-x", "waybar"]).split()]


def main():
    path = f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket2.sock"
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.connect(path)
    sock.settimeout(5)
    prev = state()
    buf = b""
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                return
            buf += data
        except socket.timeout:
            if not waybar_pids():
                return
            continue
        *lines, buf = buf.split(b"\n")
        if not any(l.decode(errors="ignore").split(">>")[0].rstrip("v2") in EVENTS for l in lines):
            continue
        cur = state()
        if cur is None:
            continue
        changed = [n for n in range(1, N + 1) if prev is None or cur[n] != prev[n]]
        prev = cur
        if changed:
            for pid in waybar_pids():
                for n in changed:
                    os.kill(pid, signal.SIGRTMIN + n)


if __name__ == "__main__":
    main()
