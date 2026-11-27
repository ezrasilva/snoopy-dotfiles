#!/usr/bin/env python3
"""Daemon de notificações do Snoopy (substitui o dunst): implementa org.freedesktop.Notifications.

Visual no mesmo padrão do OSD: janela layer-shell transparente por notificação; o cartão
arredondado (fundo, raio, "lip" 3D, sombra) fica no #card (ver notify-*.css).
Recursos: slide+fade, empilhamento animado, barra de tempo (pausa no hover), ações, barra de
progresso (hint "value"), ícone/imagem, não perturbar, histórico.

Controle (usado pela waybar e por notifyctl.sh), interface org.snoopy.Notify no mesmo objeto:
  TogglePaused, SetPaused(b), CloseAll, HistoryPop, HistoryClear
Estado para a waybar (JSON) em $XDG_RUNTIME_DIR/snoopy-notify.status.
Cliques: esquerdo = ação padrão/fecha; meio = fecha; direito = fecha todas.
"""
import html, json, warnings, math, os, re, signal, sys, time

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
STATUS = f"{RUN}/snoopy-notify.status"
PAUSED = f"{RUN}/snoopy-notify.paused"
HERE = os.path.dirname(os.path.realpath(__file__))

# geometria (precisa bater com as margens de #card nos css)
CARD_W = 372
M_L, M_R, M_T, M_B = 22, 14, 6, 24
WIN_W = CARD_W + M_L + M_R
TOP = 44                    # distância do topo da tela até a 1ª janela (abaixo da waybar)
GAP = 8 - (M_T + M_B)       # espaço visível entre cartões = 8px
MAX_VISIBLE = 5
HISTORY_MAX = 50
TIMEOUTS = {0: 4000, 1: 7000, 2: 0}   # padrão por urgência (ms); 0 = não expira

NAME, VENDOR, VERSION, SPEC = "snoopy-notify", "snoopy", "1.0", "1.2"

XML = """
<node>
 <interface name="org.freedesktop.Notifications">
  <method name="GetCapabilities"><arg direction="out" type="as"/></method>
  <method name="Notify">
   <arg direction="in" type="s"/><arg direction="in" type="u"/><arg direction="in" type="s"/>
   <arg direction="in" type="s"/><arg direction="in" type="s"/><arg direction="in" type="as"/>
   <arg direction="in" type="a{sv}"/><arg direction="in" type="i"/><arg direction="out" type="u"/>
  </method>
  <method name="CloseNotification"><arg direction="in" type="u"/></method>
  <method name="GetServerInformation">
   <arg direction="out" type="s"/><arg direction="out" type="s"/><arg direction="out" type="s"/><arg direction="out" type="s"/>
  </method>
  <signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
  <signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
 </interface>
 <interface name="org.snoopy.Notify">
  <method name="TogglePaused"/>
  <method name="SetPaused"><arg direction="in" type="b"/></method>
  <method name="CloseAll"/>
  <method name="HistoryPop"/>
  <method name="HistoryClear"/>
 </interface>
</node>
"""

GLYPHS = [  # (palavra no nome do app, glifo Nerd Font)
    (("spotify", "music", "player", "mpd", "rhythmbox"), "\U000F075A"),
    (("discord", "telegram", "whatsapp", "signal", "slack", "element", "chat", "message"), "\U000F0369"),
    (("mail", "evolution", "thunderbird", "geary"), "\U000F01EE"),
    (("firefox", "chrom", "browser", "opera", "thorium", "epiphany"), "\U000F059F"),
    (("battery", "power", "upower"), "\U000F0079"),
    (("network", "wifi", "nm-", "wi-fi"), "\U000F05A9"),
    (("bluetooth", "blueman"), "\U000F00AF"),
    (("update", "pacman", "yay", "packagekit"), "\U000F06B0"),
    (("calendar", "agenda", "reminder"), "\U000F00ED"),
    (("kdeconnect", "phone"), "\U000F011C"),
    (("screenshot", "grim", "flameshot"), "\U000F0100"),
]
G_LOW, G_NORMAL, G_CRIT, G_DND, G_DND_OFF = "\U000F02FD", "\U000F009A", "\U000F0026", "\U000F009B", "\U000F009A"
G_CLOSE = "\U000F0156"


def current_theme():
    if os.environ.get("SNOOPY_THEME") in ("day", "night"):
        return os.environ["SNOOPY_THEME"]
    try:
        s = open(os.path.expanduser("~/.config/hypr/hyprland.lua"), encoding="utf-8").read()
        return "day" if re.search(r"snoopy-(\w+)", s).group(1) == "day" else "night"
    except Exception:
        return "night"


def glyph_for(app, urgency):
    a = (app or "").lower()
    for keys, g in GLYPHS:
        if any(k in a for k in keys):
            return g
    return (G_LOW, G_NORMAL, G_CRIT)[urgency]


def safe_markup(s):
    s = re.sub(r"<img[^>]*>", "", s or "")
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    try:
        Pango.parse_markup(s, -1, "\0")
        return s
    except GLib.Error:
        return GLib.markup_escape_text(html.unescape(re.sub(r"<[^>]+>", "", s)))


def rounded_pixbuf(pb, size, radius):
    """Recorta ao centro (quadrado) e arredonda os cantos."""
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


def load_image(n):
    """Devolve (pixbuf, é_foto). Foto = imagem enviada pelo app (capa, avatar); senão ícone do tema."""
    try:
        d = n.get("image_data")
        if d:
            w, h, rs, alpha, bpc, _ch, data = d
            pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), GdkPixbuf.Colorspace.RGB,
                                                 bool(alpha), bpc, w, h, rs)
            return rounded_pixbuf(pb, 48, 15), True
        for ref in (n.get("image_path"), n.get("icon")):
            if not ref:
                continue
            path = ref[7:] if ref.startswith("file://") else ref
            if path.startswith("/") and os.path.isfile(path):
                return rounded_pixbuf(GdkPixbuf.Pixbuf.new_from_file(path), 48, 15), ref == n.get("image_path")
            info = Gtk.IconTheme.get_default().lookup_icon(ref, 32, 0)
            if info:
                return info.load_icon(), False
    except Exception as e:
        print("notify: imagem:", e, file=sys.stderr)
    return None, False


class Toast(Gtk.Window):
    def __init__(self, daemon, n):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.d = daemon
        self.n = n
        self.state, self.p = "in", 0.0
        self.hover = False
        self.dead = False
        self.y = self.ty = float(TOP)
        self.alpha, self.xoff, self.applied = 0.0, 60.0, None

        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "snoopy-notify")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        self.box = Gtk.EventBox()
        self.box.set_visible_window(False)
        self.box.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
                            | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.box.connect("enter-notify-event", self.on_enter)
        self.box.connect("leave-notify-event", self.on_leave)
        self.box.connect("button-press-event", self.on_press)
        self.add(self.box)
        self.connect("size-allocate", self.on_alloc)
        self.card = None
        self.build()
        self.realize()
        self.apply(force=True)

    # ---- conteúdo ----
    def build(self):
        n = self.n
        if self.card:
            self.card.destroy()
        urg = ("low", "normal", "critical")[n["urgency"]]
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.set_name("card")
        card.get_style_context().add_class(urg)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        card.pack_start(row, True, True, 0)

        chip = Gtk.Box()
        chip.set_name("chip")
        chip.set_valign(Gtk.Align.START)
        chip.set_halign(Gtk.Align.CENTER)
        pb, photo = load_image(n)
        if pb:
            img = Gtk.Image.new_from_pixbuf(pb)
            if photo:
                chip.get_style_context().add_class("photo")
            chip.pack_start(img, True, True, 0)
        else:
            lab = Gtk.Label(label=glyph_for(n["app"], n["urgency"]))
            lab.set_name("glyph")
            chip.pack_start(lab, True, True, 0)
        row.pack_start(chip, False, False, 0)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        row.pack_start(col, True, True, 0)

        head = Gtk.Box(spacing=8)
        app = Gtk.Label(label=(n["app"] or "Notificação").upper())
        app.set_name("app"); app.set_xalign(0); app.set_ellipsize(Pango.EllipsizeMode.END)
        tm = Gtk.Label(label=time.strftime("%H:%M", time.localtime(n["ts"])))
        tm.set_name("time")
        close = Gtk.Button(label=G_CLOSE)
        close.set_name("close"); close.set_relief(Gtk.ReliefStyle.NONE); close.set_can_focus(False)
        close.connect("clicked", lambda _b: self.d.close(n["id"], 2))
        head.pack_start(app, True, True, 0)
        head.pack_start(tm, False, False, 0)
        head.pack_start(close, False, False, 0)
        col.pack_start(head, False, False, 0)

        summary = Gtk.Label(label=n["summary"] or n["app"])
        summary.set_name("summary"); summary.set_xalign(0); summary.set_line_wrap(True)
        summary.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        summary.set_max_width_chars(30); summary.set_ellipsize(Pango.EllipsizeMode.END); summary.set_lines(2)
        col.pack_start(summary, False, False, 0)

        if n["body"]:
            body = Gtk.Label()
            body.set_markup(safe_markup(n["body"]))
            body.set_name("body"); body.set_xalign(0); body.set_line_wrap(True)
            body.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            body.set_max_width_chars(34); body.set_ellipsize(Pango.EllipsizeMode.END); body.set_lines(4)
            col.pack_start(body, False, False, 0)

        if n["value"] is not None:
            bar = Gtk.ProgressBar()
            bar.set_fraction(max(0, min(100, n["value"])) / 100)
            bar.set_margin_top(6)
            col.pack_start(bar, False, False, 0)

        acts = [a for a in n["actions"] if a[0] != "default"][:3]
        if acts:
            ab = Gtk.Box(spacing=8)
            ab.set_margin_top(8)
            for key, label in acts:
                b = Gtk.Button(label=label)
                b.get_style_context().add_class("action")
                b.set_relief(Gtk.ReliefStyle.NONE); b.set_can_focus(False)
                b.connect("clicked", lambda _b, k=key: self.d.invoke(n["id"], k))
                ab.pack_start(b, False, False, 0)
            col.pack_start(ab, False, False, 0)

        self.timer = None
        self.total = self.remaining = n["timeout"]
        if self.total > 0:
            self.timer = Gtk.ProgressBar()
            self.timer.set_name("timer"); self.timer.set_fraction(1.0)
            self.timer.set_margin_top(12)
            card.pack_start(self.timer, False, False, 0)

        self.card = card
        self.box.add(card)
        card.show_all()
        card.set_size_request(CARD_W, -1)
        self.h = card.get_preferred_height_for_width(CARD_W)[1]

    def update(self, n):
        self.n = n
        self.build()
        self.resize(WIN_W, 1)
        self.p = max(self.p, 0.999) if self.state == "in" else self.p
        self.d.layout()

    # ---- entrada ----
    def on_enter(self, _w, _e):
        self.hover = True

    def on_leave(self, _w, e):
        if e.detail != Gdk.NotifyType.INFERIOR:      # entrar num botão filho não conta como sair
            self.hover = False

    def on_press(self, _w, e):
        if e.button == 1:
            if any(a[0] == "default" for a in self.n["actions"]):
                self.d.emit("ActionInvoked", "(us)", self.n["id"], "default")
            self.d.close(self.n["id"], 2)
        elif e.button == 2:
            self.d.close(self.n["id"], 2)
        elif e.button == 3:
            self.d.close_all()
        return True

    def on_alloc(self, _w, a):
        # só o cartão recebe cliques; a margem da sombra deixa passar
        r = cairo.RectangleInt(M_L, M_T, CARD_W, max(1, a.height - M_T - M_B))
        gdkwin = self.get_window()
        if gdkwin:
            gdkwin.input_shape_combine_region(cairo.Region(r), 0, 0)

    # ---- animação ----
    def leave(self):
        self.state, self.p = "out", 0.0

    def step(self, dt):
        if self.state == "in":
            self.p = min(1.0, self.p + dt / 0.32)
            e = 1 - (1 - self.p) ** 3
            self.alpha, self.xoff = e, (1 - e) * 64
            if self.p >= 1.0:
                self.state = "idle"
        elif self.state == "out":
            self.p = min(1.0, self.p + dt / 0.22)
            self.alpha, self.xoff = 1 - self.p, self.p * 36
            if self.p >= 1.0:
                self.dead = True
        else:
            self.alpha, self.xoff = 1.0, 0.0
        self.y += (self.ty - self.y) * (1 - math.exp(-dt * 16))
        if abs(self.ty - self.y) < 0.4:
            self.y = self.ty
        if self.state != "out" and self.total > 0 and not self.hover:
            self.remaining -= dt * 1000
            if self.timer:
                self.timer.set_fraction(max(0.0, self.remaining / self.total))
            if self.remaining <= 0:
                self.d.close(self.n["id"], 1)
        self.apply()

    def apply(self, force=False):
        cur = (round(self.y), round(self.xoff), round(self.alpha, 2))
        if cur == self.applied and not force:
            return
        self.applied = cur
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, cur[0])
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, -cur[1])
        self.set_opacity(cur[2])


class Daemon:
    def __init__(self):
        self.conn = None
        self.next_id = 0
        self.toasts, self.leaving, self.queue, self.history = [], [], [], []
        self.paused = os.path.exists(PAUSED)
        self.silenced = 0
        self.tick_id, self.last = None, 0.0

        self.provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        self.provider.load_from_path(os.path.join(HERE, f"notify-{current_theme()}.css"))
        self.write_status()

    # ---- D-Bus ----
    def emit(self, sig, fmt, *args):
        if self.conn:
            self.conn.emit_signal(None, "/org/freedesktop/Notifications", "org.freedesktop.Notifications",
                                  sig, GLib.Variant(fmt, args))

    def on_call(self, _c, _sender, _path, iface, method, params, inv):
        try:
            a = params.unpack()
            if iface == "org.freedesktop.Notifications":
                if method == "GetCapabilities":
                    inv.return_value(GLib.Variant("(as)", ([
                        "body", "body-markup", "actions", "icon-static", "persistence"],)))
                elif method == "Notify":
                    inv.return_value(GLib.Variant("(u)", (self.notify(*a),)))
                elif method == "CloseNotification":
                    self.close(a[0], 3)
                    inv.return_value(None)
                elif method == "GetServerInformation":
                    inv.return_value(GLib.Variant("(ssss)", (NAME, VENDOR, VERSION, SPEC)))
            else:
                if method == "TogglePaused":
                    self.set_paused(not self.paused)
                elif method == "SetPaused":
                    self.set_paused(a[0])
                elif method == "CloseAll":
                    self.close_all()
                elif method == "HistoryPop":
                    self.history_pop()
                elif method == "HistoryClear":
                    self.history.clear(); self.write_status()
                inv.return_value(None)
        except Exception as e:
            print("notify:", method, e, file=sys.stderr)
            inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", str(e))

    # ---- núcleo ----
    def find(self, nid):
        return next((t for t in self.toasts if t.n["id"] == nid), None)

    def notify(self, app, rid, icon, summary, body, actions, hints, timeout, force=False):
        urg = hints.get("urgency", 1)
        urg = urg if urg in (0, 1, 2) else 1
        tag = (hints.get("x-dunst-stack-tag") or hints.get("synchronous")
               or hints.get("x-canonical-private-synchronous"))
        existing = self.find(rid) if rid else None
        if not existing and tag:
            existing = next((t for t in self.toasts if t.n.get("tag") == tag), None)
        if existing:
            nid = existing.n["id"]
        elif rid:
            nid = rid
        else:
            self.next_id += 1
            nid = self.next_id
        self.next_id = max(self.next_id, nid)
        if timeout < 0:
            timeout = TIMEOUTS[urg]
        value = hints.get("value")
        n = dict(id=nid, app=app, icon=icon, summary=summary, body=body, urgency=urg, tag=tag, ts=time.time(),
                 actions=list(zip(actions[0::2], actions[1::2])), timeout=timeout,
                 value=value if isinstance(value, int) else None,
                 transient=bool(hints.get("transient")),
                 image_data=hints.get("image-data") or hints.get("image_data") or hints.get("icon_data"),
                 image_path=hints.get("image-path") or hints.get("image_path"))
        if self.paused and urg < 2 and not force:
            self.silenced += 1
            self.archive(n)
            self.write_status()
            return nid
        self.queue = [q for q in self.queue if q["id"] != nid]
        if existing:
            existing.update(n)
        elif len(self.toasts) >= MAX_VISIBLE:
            self.queue.append(n)
        else:
            self.show(n)
        return nid

    def show(self, n):
        t = Toast(self, n)
        self.toasts.insert(0, t)
        self.layout()
        t.y = t.ty
        t.apply(force=True)
        t.show_all()
        self.ensure_tick()

    def layout(self):
        y = TOP
        for t in self.toasts:
            t.ty = float(y)
            y += t.h + GAP
        self.ensure_tick()

    def archive(self, n):
        if not n.get("transient"):
            self.history.append(n)
            del self.history[:-HISTORY_MAX]

    def close(self, nid, reason):
        q = next((x for x in self.queue if x["id"] == nid), None)
        if q:
            self.queue.remove(q)
            self.archive(q)
            self.emit("NotificationClosed", "(uu)", nid, reason)
            self.write_status()
            return
        t = self.find(nid)
        if not t:
            return
        self.toasts.remove(t)
        self.leaving.append(t)
        t.leave()
        self.archive(t.n)
        self.emit("NotificationClosed", "(uu)", nid, reason)
        while self.queue and len(self.toasts) < MAX_VISIBLE:
            self.show(self.queue.pop(0))
        self.layout()
        self.write_status()

    def close_all(self):
        for n in list(self.queue):
            self.close(n["id"], 2)
        for t in list(self.toasts):
            self.close(t.n["id"], 2)

    def invoke(self, nid, key):
        self.emit("ActionInvoked", "(us)", nid, key)
        self.close(nid, 2)

    def history_pop(self):
        if not self.history:
            return
        n = self.history.pop()
        n["ts"] = time.time()
        n["timeout"] = max(n["timeout"], 6000)
        if self.find(n["id"]):
            self.write_status()
            return
        self.show(n) if len(self.toasts) < MAX_VISIBLE else self.queue.append(n)
        self.write_status()

    def set_paused(self, on):
        on = bool(on)
        if on == self.paused:
            return
        say = lambda title, body, g: self.notify(  # noqa: E731
            "Snoopy", 0, "", title, body, [], {"x-dunst-stack-tag": "snoopy-dnd", "urgency": 0}, 2500, force=True)
        if on:
            say("Não perturbe ativado", "Só avisos críticos vão aparecer.", G_DND)
            self.paused = True
            open(PAUSED, "w").close()
        else:
            self.paused = False
            try:
                os.unlink(PAUSED)
            except FileNotFoundError:
                pass
            n = self.silenced
            self.silenced = 0
            say("Notificações ativas", f"{n} silenciada(s) no histórico." if n else "Tudo de volta ao normal.", G_DND_OFF)
        self.write_status()

    # ---- ticker ----
    def ensure_tick(self):
        if self.tick_id is None:
            self.last = time.monotonic()
            self.tick_id = GLib.timeout_add(16, self.tick)

    def tick(self):
        now = time.monotonic()
        dt, self.last = min(now - self.last, 0.1), now
        for t in list(self.toasts) + list(self.leaving):
            t.step(dt)
        for t in list(self.leaving):
            if t.dead:
                self.leaving.remove(t)
                t.destroy()
        if not self.toasts and not self.leaving:
            self.tick_id = None
            return False
        return True

    def write_status(self):
        hist = len(self.history)
        if self.paused:
            text = "\U000F009B" + (f" {self.silenced}" if self.silenced else "")
            cls = "paused"
            tip = (f"<b>Não perturbar ativado</b>\n{self.silenced} silenciada(s)\n\n"
                   "<small>Clique esq.: ativar notificações\nClique dir.: reabrir a última\n"
                   "Clique do meio: limpar histórico</small>")
        else:
            text, cls = "\U000F009A", "active"
            tip = (f"<b>Notificações ativas</b>\n{hist} no histórico\n\n"
                   "<small>Clique esq.: não perturbar\nClique dir.: reabrir a última\n"
                   "Clique do meio: limpar histórico</small>")
        tmp = STATUS + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"text": text, "tooltip": tip, "class": cls}, f)
        os.replace(tmp, STATUS)


def main():
    d = Daemon()
    info = Gio.DBusNodeInfo.new_for_xml(XML)

    def acquired(conn, _name):
        d.conn = conn
        for iface in info.interfaces:
            conn.register_object("/org/freedesktop/Notifications", iface, d.on_call, None, None)

    def lost(_conn, _name):
        print("notify: não consegui o nome org.freedesktop.Notifications (outro daemon rodando?)", file=sys.stderr)
        Gtk.main_quit()

    Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.Notifications", Gio.BusNameOwnerFlags.REPLACE,
                     acquired, None, lost)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: Gtk.main_quit() or True)
    Gtk.main()


if __name__ == "__main__":
    main()
