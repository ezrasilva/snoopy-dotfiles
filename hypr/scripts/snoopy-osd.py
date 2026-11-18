#!/usr/bin/env python3
"""OSD do Snoopy (volume, brilho, microfone): cartão arredondado flutuante embaixo, no centro.

Daemon único: osd.sh manda uma linha JSON para o FIFO $XDG_RUNTIME_DIR/snoopy-osd.fifo, ex.:
  {"k": "volume", "v": 45, "m": false}   {"k": "brightness", "v": 60}   {"k": "mic", "m": true}
A janela é transparente e click-through; o visual (fundo, raio, "lip") fica no #card (ver osd-*.css).
"""
import fcntl, json, os, re, stat, sys

import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402
import cairo  # noqa: E402

RUN = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
FIFO = f"{RUN}/snoopy-osd.fifo"
HERE = os.path.dirname(os.path.realpath(__file__))
HOLD_MS, FADE_STEPS, FADE_MS = 1400, 10, 22

VOL = ["\U000F057F", "\U000F0580", "\U000F057E"]      # baixo, médio, alto
VOL_MUTE = "\U000F075F"
BRI = ["\U000F00DE", "\U000F00DF", "\U000F00E0"]
MIC_ON, MIC_OFF = "\U000F036C", "\U000F036D"


def current_theme():
    try:
        s = open(os.path.expanduser("~/.config/hypr/hyprland.lua"), encoding="utf-8").read()
        return "day" if re.search(r"snoopy-(\w+)", s).group(1) == "day" else "night"
    except Exception:
        return "night"


class Osd(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.theme = None
        self.provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)

        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "snoopy-osd")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 90)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        card.set_name("card")
        self.chip = Gtk.Label()
        self.chip.set_name("chip")
        self.bar = Gtk.ProgressBar()
        self.bar.set_valign(Gtk.Align.CENTER)
        self.bar.set_hexpand(True)
        self.text = Gtk.Label()
        self.text.set_name("text")
        self.text.set_hexpand(True)
        self.text.set_xalign(0)
        self.pct = Gtk.Label()
        self.pct.set_name("pct")
        self.pct.set_width_chars(4)
        self.pct.set_xalign(1)
        for w in (self.chip, self.bar, self.text, self.pct):
            card.pack_start(w, w in (self.bar, self.text), True, 0)
        self.add(card)
        card.show_all()
        self.realize()
        self.input_shape_combine_region(cairo.Region())     # click-through
        self.hide_id = self.fade_id = None

    def load_theme(self):
        t = current_theme()
        if t != self.theme:
            self.theme = t
            self.provider.load_from_path(os.path.join(HERE, f"osd-{t}.css"))

    def show_msg(self, m):
        self.load_theme()
        kind = m.get("k")
        muted = bool(m.get("m"))
        v = max(0, min(100, int(m.get("v", 0))))
        ctx = self.chip.get_style_context()
        for c in ("volume", "brightness", "mic", "off"):
            ctx.remove_class(c)
        if kind == "mic":
            self.chip.set_text(MIC_OFF if muted else MIC_ON)
            ctx.add_class("off" if muted else "mic")
            self.text.set_text("Microfone mudo" if muted else "Microfone ligado")
            self.bar.hide(); self.pct.hide(); self.text.show()
        else:
            if kind == "volume":
                icon = VOL_MUTE if muted or v == 0 else VOL[0 if v < 34 else 1 if v < 67 else 2]
                ctx.add_class("off" if muted else "volume")
            else:
                icon = BRI[0 if v < 34 else 1 if v < 67 else 2]
                ctx.add_class("brightness")
            self.chip.set_text(icon)
            self.bar.set_fraction(0 if muted else v / 100)
            self.pct.set_text("mudo" if muted else f"{v}%")
            self.text.hide(); self.bar.show(); self.pct.show()
        self.set_opacity(1.0)
        self.show()
        if self.fade_id:
            GLib.source_remove(self.fade_id); self.fade_id = None
        if self.hide_id:
            GLib.source_remove(self.hide_id)
        self.hide_id = GLib.timeout_add(HOLD_MS, self.start_fade)

    def start_fade(self):
        self.hide_id = None
        self.step = FADE_STEPS
        self.fade_id = GLib.timeout_add(FADE_MS, self.fade)
        return False

    def fade(self):
        self.step -= 1
        if self.step <= 0:
            self.hide(); self.fade_id = None
            return False
        self.set_opacity(self.step / FADE_STEPS)
        return True


def main():
    lock = open(f"{RUN}/snoopy-osd.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return                                  # já existe um daemon
    try:                                            # um arquivo comum no lugar do FIFO faz a leitura girar em falso
        if not stat.S_ISFIFO(os.stat(FIFO).st_mode):
            os.unlink(FIFO)
    except FileNotFoundError:
        pass
    if not os.path.exists(FIFO):
        os.mkfifo(FIFO, 0o600)
    fd = os.open(FIFO, os.O_RDWR | os.O_NONBLOCK)   # RDWR: nunca bloqueia quem escreve
    try:                                            # descarta mensagens velhas
        while os.read(fd, 4096):
            pass
    except BlockingIOError:
        pass
    osd = Osd()
    buf = b""

    def on_data(_fd, _cond):
        nonlocal buf
        try:
            chunk = os.read(fd, 4096)
        except BlockingIOError:
            return True
        buf += chunk
        *lines, buf = buf.split(b"\n")
        for line in lines:
            try:
                osd.show_msg(json.loads(line))
            except Exception as e:
                print("osd:", e, file=sys.stderr)
        return True

    # unix_fd_add só dispara quando há dados de fato (io_add_watch girava em falso com o FIFO O_RDWR)
    GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, fd, GLib.IOCondition.IN, on_data)
    Gtk.main()


if __name__ == "__main__":
    main()
