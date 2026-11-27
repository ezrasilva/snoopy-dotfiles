#!/usr/bin/env python3
"""Popup "Tocando agora" do Snoopy (estilo macOS): capa, título/artista, barra de progresso com tempos,
controles e volume. Lê/controla qualquer player MPRIS (Spotify, navegador, KDE Connect...).

Abre embaixo do cursor (clique no módulo de mídia da waybar). Rodar de novo fecha (toggle).
Fecha sozinho ao tirar o mouse de cima (ou depois de 5s se nunca entrou). Esc também fecha.
O visual fica no #card (ver media-*.css); a janela é transparente, então o raio é real.
"""
import colorsys, fcntl, hashlib, math, os, re, signal, subprocess, sys, threading, urllib.request, warnings

import gi
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402
import cairo  # noqa: E402

warnings.filterwarnings("ignore")
RUN = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
HERE = os.path.dirname(os.path.realpath(__file__))
ART_DIR = f"{RUN}/snoopy-media-art"

CARD_W = 372
M_L, M_R, M_T, M_B = 20, 20, 6, 26
POP_W = CARD_W + M_L + M_R
TOP = 46
ART = 92

PLAYER = "org.mpris.MediaPlayer2.Player"
ICON_PREV, ICON_NEXT = "\U000F04AE", "\U000F04AD"
ICON_PLAY, ICON_PAUSE = "\U000F040A", "\U000F03E4"
ICON_VOL_LO, ICON_VOL_HI = "\U000F057F", "\U000F057E"
ICON_NOTE = "\U000F0386"
APPS = [("spotify", "", "Spotify"), ("firefox", "\U000F0239", "Firefox"), ("chrom", "", "Chromium"),
        ("brave", "\U000F0599", "Brave"), ("vlc", "\U000F057C", "VLC"), ("mpv", "", "mpv"),
        ("kdeconnect", "\U000F011C", "Celular")]


def current_theme():
    if os.environ.get("SNOOPY_THEME") in ("day", "night"):
        return os.environ["SNOOPY_THEME"]
    try:
        s = open(os.path.expanduser("~/.config/hypr/hyprland.lua"), encoding="utf-8").read()
        return "day" if re.search(r"snoopy-(\w+)", s).group(1) == "day" else "night"
    except Exception:
        return "night"


def fmt(us):
    s = max(0, int(us // 1_000_000))
    return f"{s // 60}:{s % 60:02d}"


def rounded_pixbuf(pb, size, radius):
    w, h = pb.get_width(), pb.get_height()
    s = size / min(w, h)
    pb = pb.scale_simple(max(size, round(w * s)), max(size, round(h * s)), GdkPixbuf.InterpType.BILINEAR)
    x, y = (pb.get_width() - size) // 2, (pb.get_height() - size) // 2
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surf)
    r = radius
    c.new_sub_path()
    c.arc(size - r, r, r, -math.pi / 2, 0); c.arc(size - r, size - r, r, 0, math.pi / 2)
    c.arc(r, size - r, r, math.pi / 2, math.pi); c.arc(r, r, r, math.pi, 3 * math.pi / 2)
    c.close_path(); c.clip()
    Gdk.cairo_set_source_pixbuf(c, pb, -x, -y)
    c.paint()
    return Gdk.pixbuf_get_from_surface(surf, 0, 0, size, size)


def accent_from(pb):
    """Cor de destaque da capa: média ponderada por saturação, ajustada para contrastar com o cartão."""
    small = pb.scale_simple(16, 16, GdkPixbuf.InterpType.BILINEAR)
    px, rs, n = small.get_pixels(), small.get_rowstride(), small.get_n_channels()
    acc, tot = [0.0, 0.0, 0.0], 0.0
    for y in range(16):
        for x in range(16):
            r, g, b = (px[y * rs + x * n + i] / 255 for i in range(3))
            _, s, v = colorsys.rgb_to_hsv(r, g, b)
            wgt = 0.05 + s * s * v
            acc[0] += r * wgt; acc[1] += g * wgt; acc[2] += b * wgt; tot += wgt
    h, s, v = colorsys.rgb_to_hsv(*(c / tot for c in acc))
    r, g, b = colorsys.hsv_to_rgb(h, max(s, 0.45), min(max(v, 0.42), 0.68))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def hypr_cursor():
    try:
        out = subprocess.run(["hyprctl", "cursorpos"], capture_output=True, text=True, timeout=1).stdout
        x, y = (int(v) for v in out.replace(" ", "").split(","))
        return x, y
    except Exception:
        return None


class Popup(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.proxy = None
        self.meta, self.status, self.length, self.trackid = {}, "Stopped", 0, None
        self.art_url, self.dragging, self.entered = None, False, False
        self.closing, self.p, self.close_id = False, 0.0, None
        self.accent_provider = Gtk.CssProvider()
        self.provider = Gtk.CssProvider()
        scr = Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(scr, self.provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        Gtk.StyleContext.add_provider_for_screen(scr, self.accent_provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.provider.load_from_path(os.path.join(HERE, f"media-{current_theme()}.css"))

        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "snoopy-media")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        cur = hypr_cursor()
        left = (cur[0] - POP_W // 2) if cur else 340
        try:
            mw = Gdk.Display.get_default().get_monitor(0).get_geometry().width
        except Exception:
            mw = 1920
        self.left = max(0, min(left, mw - POP_W))
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, self.left)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, TOP - 14)

        self.build()
        self.connect("key-press-event", lambda _w, e: self.start_close() if e.keyval == Gdk.KEY_Escape else None)
        self.connect("size-allocate", self.on_alloc)
        self.connect_player()
        if not self.proxy:
            sys.exit(0)
        self.realize()
        self.set_opacity(0)
        self.show_all()
        GLib.timeout_add(16, self.animate)
        GLib.timeout_add(500, self.poll)
        GLib.timeout_add(5000, self.idle_close)

    # ---- UI ----
    def build(self):
        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        ev.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        ev.connect("enter-notify-event", self.on_enter)
        ev.connect("leave-notify-event", self.on_leave)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        card.set_name("card")
        card.set_size_request(CARD_W, -1)
        ev.add(card)
        self.add(ev)

        top = Gtk.Box(spacing=16)
        self.art = Gtk.Box()
        self.art.set_name("art")
        self.art.set_size_request(ART, ART)
        self.art.set_valign(Gtk.Align.START)
        self.art_img = Gtk.Image()
        self.art_glyph = Gtk.Label(label=ICON_NOTE)
        self.art_glyph.set_name("artglyph")
        self.art.pack_start(self.art_glyph, True, True, 0)
        top.pack_start(self.art, False, False, 0)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.set_valign(Gtk.Align.CENTER)
        self.app = Gtk.Label(); self.app.set_name("app"); self.app.set_xalign(0)
        self.title = Gtk.Label(); self.title.set_name("title"); self.title.set_xalign(0)
        self.artist = Gtk.Label(); self.artist.set_name("artist"); self.artist.set_xalign(0)
        self.album = Gtk.Label(); self.album.set_name("album"); self.album.set_xalign(0)
        self.title.set_line_wrap(True); self.title.set_lines(2); self.title.set_max_width_chars(22)
        for lab in (self.title, self.artist, self.album):
            lab.set_ellipsize(Pango.EllipsizeMode.END)
        self.title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.artist.set_max_width_chars(24); self.album.set_max_width_chars(26)
        for w in (self.app, self.title, self.artist, self.album):
            col.pack_start(w, False, False, 0)
        top.pack_start(col, True, True, 0)
        card.pack_start(top, False, False, 0)

        prog = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.seek = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 0.001)
        self.seek.set_draw_value(False)
        self.seek.set_name("seek")
        self.seek.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.seek.connect("button-press-event", lambda *_: setattr(self, "dragging", True) or False)
        self.seek.connect("button-release-event", self.on_seek_release)
        self.seek.connect("value-changed", self.on_seek_move)
        prog.pack_start(self.seek, False, False, 0)
        times = Gtk.Box()
        self.t_cur = Gtk.Label(label="0:00"); self.t_cur.set_name("time")
        self.t_left = Gtk.Label(label="-0:00"); self.t_left.set_name("time")
        times.pack_start(self.t_cur, False, False, 0)
        times.pack_end(self.t_left, False, False, 0)
        prog.pack_start(times, False, False, 0)
        card.pack_start(prog, False, False, 0)

        ctl = Gtk.Box(spacing=18)
        ctl.set_halign(Gtk.Align.CENTER)
        self.b_prev = self.button(ICON_PREV, "ctl", lambda: self.call("Previous"))
        self.b_play = self.button(ICON_PLAY, "play", lambda: self.call("PlayPause"))
        self.b_next = self.button(ICON_NEXT, "ctl", lambda: self.call("Next"))
        for b in (self.b_prev, self.b_play, self.b_next):
            ctl.pack_start(b, False, False, 0)
        card.pack_start(ctl, False, False, 0)

        vol = Gtk.Box(spacing=10)
        lo = Gtk.Label(label=ICON_VOL_LO); lo.set_name("volicon")
        hi = Gtk.Label(label=ICON_VOL_HI); hi.set_name("volicon")
        self.vol = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.vol.set_draw_value(False); self.vol.set_name("vol")
        self.vol.set_value(self.get_volume())
        self.vol_id = None
        self.vol.connect("value-changed", self.on_vol)
        vol.pack_start(lo, False, False, 0)
        vol.pack_start(self.vol, True, True, 0)
        vol.pack_start(hi, False, False, 0)
        card.pack_start(vol, False, False, 0)

    def button(self, glyph, name, fn):
        b = Gtk.Button(label=glyph)
        b.set_name(name); b.set_relief(Gtk.ReliefStyle.NONE); b.set_can_focus(False)
        b.connect("clicked", lambda _b: fn())
        return b

    # ---- MPRIS ----
    def connect_player(self):
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        names = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames",
                              None, GLib.VariantType("(as)"), Gio.DBusCallFlags.NONE, 2000, None).unpack()[0]
        players = [n for n in names if n.startswith("org.mpris.MediaPlayer2.")]
        best = None
        for n in players:
            try:
                p = Gio.DBusProxy.new_sync(bus, Gio.DBusProxyFlags.NONE, None, n, "/org/mpris/MediaPlayer2", PLAYER, None)
                st = p.get_cached_property("PlaybackStatus")
                st = st.unpack() if st else ""
                if best is None or st == "Playing":
                    best = p
                if st == "Playing":
                    break
            except Exception:
                continue
        if not best:
            return
        self.proxy, self.bus = best, bus
        self.player_name = best.get_name().replace("org.mpris.MediaPlayer2.", "")
        best.connect("g-properties-changed", lambda *_: self.refresh())
        self.refresh()

    def call(self, method):
        try:
            self.proxy.call_sync(method, None, Gio.DBusCallFlags.NONE, 1000, None)
        except Exception as e:
            print("media:", method, e, file=sys.stderr)
        GLib.timeout_add(120, lambda: self.refresh() or False)

    def position(self):
        try:
            r = self.bus.call_sync(self.proxy.get_name(), "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties",
                                   "Get", GLib.Variant("(ss)", (PLAYER, "Position")), GLib.VariantType("(v)"),
                                   Gio.DBusCallFlags.NONE, 500, None)
            return int(r.unpack()[0])
        except Exception:
            return 0

    def refresh(self):
        m = self.proxy.get_cached_property("Metadata")
        m = m.unpack() if m else {}
        st = self.proxy.get_cached_property("PlaybackStatus")
        self.status = st.unpack() if st else "Stopped"
        self.length = int(m.get("mpris:length", 0) or 0)
        self.trackid = m.get("mpris:trackid")
        title = m.get("xesam:title") or "Sem título"
        artist = ", ".join(m.get("xesam:artist") or [])
        self.title.set_text(title)
        self.artist.set_text(artist)
        self.album.set_text(m.get("xesam:album") or "")
        self.album.set_visible(bool(m.get("xesam:album")))
        pl = self.player_name.lower()
        glyph, label = next(((g, n) for k, g, n in APPS if k in pl), (ICON_NOTE, self.player_name.split(".")[0].title()))
        self.app.set_text(f"{glyph}  {label.upper()}")
        self.b_play.set_label(ICON_PAUSE if self.status == "Playing" else ICON_PLAY)
        self.seek.set_sensitive(self.length > 0)
        url = m.get("mpris:artUrl")
        if url != self.art_url:
            self.art_url = url
            self.load_art(url)
        self.poll()
        return False

    def poll(self):
        if self.closing:
            return False
        if not self.dragging:
            pos = self.position()
            self.set_progress(pos)
        return True

    def set_progress(self, pos):
        self.updating = True
        self.seek.set_value(pos / self.length if self.length else 0)
        self.updating = False
        self.t_cur.set_text(fmt(pos))
        self.t_left.set_text("-" + fmt(max(0, self.length - pos)) if self.length else "")

    def on_seek_move(self, _s):
        if getattr(self, "updating", False) or not self.length:
            return
        self.t_cur.set_text(fmt(self.seek.get_value() * self.length))
        self.t_left.set_text("-" + fmt(self.length * (1 - self.seek.get_value())))

    def on_seek_release(self, _s, _e):
        self.dragging = False
        if self.length and self.trackid:
            pos = int(self.seek.get_value() * self.length)
            try:
                self.proxy.call_sync("SetPosition", GLib.Variant("(ox)", (self.trackid, pos)),
                                     Gio.DBusCallFlags.NONE, 1000, None)
            except Exception as e:
                print("media: seek", e, file=sys.stderr)
        return False

    # ---- capa ----
    def load_art(self, url):
        if not url:
            self.set_art(None)
            return
        if url.startswith("file://"):
            self.set_art(url[7:])
            return
        os.makedirs(ART_DIR, exist_ok=True)
        path = f"{ART_DIR}/{hashlib.md5(url.encode()).hexdigest()}"
        if os.path.exists(path):
            self.set_art(path)
            return

        def fetch():
            try:
                with urllib.request.urlopen(url, timeout=6) as r, open(path, "wb") as f:
                    f.write(r.read())
                GLib.idle_add(lambda: self.set_art(path) if self.art_url == url else None)
            except Exception as e:
                print("media: capa", e, file=sys.stderr)
        threading.Thread(target=fetch, daemon=True).start()

    def set_art(self, path):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(path) if path else None
        except Exception:
            pb = None
        for w in self.art.get_children():
            self.art.remove(w)
        if pb:
            self.art_img.set_from_pixbuf(rounded_pixbuf(pb, ART, 22))
            self.art.pack_start(self.art_img, True, True, 0)
            self.art.get_style_context().add_class("photo")
            col = accent_from(pb)
        else:
            self.art.pack_start(self.art_glyph, True, True, 0)
            self.art.get_style_context().remove_class("photo")
            col = None
        self.art.show_all()
        css = ""
        if col:
            css = (f"#play {{ background-color: {col}; color: #fff8e6; }} #play:hover {{ background-color: shade({col}, 1.12); }}"
                   f" #seek highlight {{ background-color: {col}; }} #vol highlight {{ background-color: {col}; }}")
        self.accent_provider.load_from_data(css.encode())

    # ---- volume ----
    def get_volume(self):
        try:
            out = subprocess.run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], capture_output=True, text=True,
                                 timeout=1).stdout
            return float(out.split()[1]) * 100
        except Exception:
            return 50

    def on_vol(self, s):
        if self.vol_id:
            GLib.source_remove(self.vol_id)
        v = int(s.get_value())
        self.vol_id = GLib.timeout_add(50, lambda: subprocess.Popen(
            ["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{v}%"]) and False)

    # ---- janela ----
    def on_alloc(self, _w, a):
        gw = self.get_window()
        if gw:
            gw.input_shape_combine_region(cairo.Region(cairo.RectangleInt(
                M_L, M_T, CARD_W, max(1, a.height - M_T - M_B))), 0, 0)

    def on_enter(self, *_):
        self.entered = True
        if self.close_id:
            GLib.source_remove(self.close_id)
            self.close_id = None

    def on_leave(self, _w, e):
        if e.detail == Gdk.NotifyType.INFERIOR or not self.entered or self.dragging:
            return
        if not self.close_id:
            self.close_id = GLib.timeout_add(600, self.start_close)

    def idle_close(self):
        if not self.entered:
            self.start_close()
        return False

    def start_close(self):
        if not self.closing:
            self.closing, self.p = True, 0.0
        return False

    def animate(self):
        dt = 0.016
        if self.closing:
            self.p = min(1.0, self.p + dt / 0.16)
            self.set_opacity(1 - self.p)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, int(TOP - 10 * self.p))
            if self.p >= 1.0:
                Gtk.main_quit()
                return False
        elif self.p < 1.0:
            self.p = min(1.0, self.p + dt / 0.26)
            e = 1 - (1 - self.p) ** 3
            self.set_opacity(e)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, int(TOP - 14 * (1 - e)))
        return True


def main():
    os.makedirs(RUN, exist_ok=True)
    lock = open(f"{RUN}/snoopy-media.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:                                  # já aberto: pede para fechar (toggle)
        lock.seek(0)
        try:
            os.kill(int(lock.read().strip()), signal.SIGUSR1)
        except Exception:
            pass
        return
    lock.seek(0); lock.truncate(); lock.write(str(os.getpid())); lock.flush()
    pop = Popup()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: pop.start_close() or True)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: Gtk.main_quit() or True)
    Gtk.main()


if __name__ == "__main__":
    main()
