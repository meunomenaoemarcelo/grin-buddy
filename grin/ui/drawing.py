"""Painting the rows on the canvas."""
from datetime import datetime
import time

from grin import cartridge, frog, store, windows
from grin.i18n import t
from grin.ui.theme import BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER, GREEN, AMBER, RED, COLS, TABS, PAGE, COMMANDS, LOW_DISK  # noqa: F401


def on_monitor(x, y):
    import ctypes
    from ctypes.wintypes import POINT
    monitor = ctypes.windll.user32.MonitorFromPoint
    monitor.argtypes = (POINT, ctypes.c_uint)
    monitor.restype = ctypes.c_void_p
    return bool(monitor(POINT(x, y), 0))


class Drawing:
    # ---- drawing
    def put(self, text, x, y, color=TEXT, kind="n", anchor="w", room=None):
        f = self.fonts[kind]
        if room is not None and f.measure(text) > room:
            while text and f.measure(text + "…") > room:
                text = text[:-1]
            text += "…"
        self.c.create_text(x, y, text=text, fill=color, font=f, anchor=anchor)

    def box(self, x, y, a, b, fill="", line=""):
        self.c.create_rectangle(x, y, a, b, fill=fill, outline=line)

    def button(self, key, x, y, a, b, action, fill=BG, line=""):
        self.hot[key] = (x, y, a, b, action)
        self.box(x, y, a, b, HOVER if self.hover == key else fill, line)

    def face(self):
        now = time.monotonic()
        if now >= getattr(self, "change_after", 0):
            frame = self.requested_face(now)
            if frame != getattr(self, "frame", None):
                self.frame, self.change_after = frame, now + 0.8
        return self.frame

    def requested_face(self, now):
        if self.server and self.server.review.state == "recording":
            return frog.lines("work")
        if self.questions or self.mode:
            return frog.lines("ask")
        if self.message and now < self.until:
            return frog.lines("happy")
        states = {j["state"] for j in self.jobs if not j["stale"]}
        for state, name in (("error", "sad"), ("running", "work"), ("ok", "happy")):
            if state in states:
                return frog.lines(name)
        if self.tab or store.config()["focus"]:
            return frog.lines("awake")
        return frog.idle(now - self.born)

    def draw(self):
        if self.grab and self.moved:
            return
        dx, dy, w = self.dx, self.dy, self.w
        self.c.delete("all")
        self.hot = {}
        if self.small:
            mark = " ?" if self.questions else ""
            running = next((j for j in self.jobs if j["state"] == "running" and j["pct"] is not None), None)
            text = "(o)_(o)" + mark + (f" {running['pct']:.0f}%" if running else "")
            size = (len(text) + 3) * dx, round(2.2 * dy)
            self.entry.place_forget()
            self.button("grow", 0, 0, size[0] - 1, size[1] - 1, self.shrink, BG, LINE)
            self.put(text, size[0] / 2, size[1] / 2, GREEN, "b", "center")
            return self.size(*size)
        self.build()
        for i, text in enumerate(self.face()):
            self.put(text, 3 * dx, (1.25 + i) * dy, GREEN)
        now = cartridge.active()
        up = 0.5 * dy if now else 0
        self.put("G R I N", 21 * dx, 1.55 * dy - up, GREEN, "b")
        self.put(datetime.now().strftime("%H:%M"), 21 * dx, 3.25 * dy - up, TEXT, "clock")
        if now:
            self.put(now[1]["name"], 21 * dx, 4.65 * dy, SOFT, room=27 * dx)
        self.button("small", w - 6 * dx, dy * 0.5, w - dx, 2 * dy, self.shrink)
        self.put("[-]", w - 3.5 * dx, 1.25 * dy, SOFT, anchor="center")
        y, wide = 5.5 * dy, (w - 4 * dx) / 3
        for i, name in enumerate(TABS):
            x, on = 2 * dx + i * wide, self.tab == name
            self.button(name, x, y, x + wide, y + self.row, lambda n=name: self.open(n), ACTIVE if on else BG)
            if on:
                self.box(x, y + self.row - 2, x + wide, y + self.row, GREEN)
            self.put(t(name), x + wide / 2, y + self.row / 2, GREEN if on else SOFT, "b" if on else "n", "center")
        y += self.row + 0.35 * dy
        for i, (kind, data) in enumerate(self.rows[:2 * PAGE]):
            y = self.draw_row(i, kind, data, y)
        y += 0.4 * dy
        self.box(2 * dx, y, w - 2 * dx, y + 2.35 * dy, FIELD, GREEN if self.mode == "eject" else LINE)
        self.put("grin>", 3 * dx, y + 1.17 * dy, GREEN, "b")
        self.entry.place(x=9 * dx, y=round(y + 0.42 * dy), width=w - 16 * dx, height=round(1.5 * dy))
        self.button("palette", w - 6 * dx, y + 2, w - 2 * dx - 2, y + 2.35 * dy - 2, self.palette, FIELD)
        self.put("/", w - 4 * dx, y + 1.15 * dy, SOFT, "b", "center")
        h = round(y + 3 * dy)
        self.box(0, 0, w - 1, h - 1, "", LINE)
        self.size(w, h)

    def palette(self):
        self.value.set("" if self.value.get() else "/")
        self.entry.icursor("end")
        self.entry.focus_set()

    def draw_row(self, i, kind, data, y):
        dx, w, h = self.dx, self.w, self.row
        middle = y + h / 2
        if kind == "buttons":
            x = 2 * dx
            for name, action, color in data:
                a = x + (len(name) + 2) * dx
                self.button((i, name), x, y + 2, a, y + h - 2, action, FIELD, LINE)
                self.put(name, x + dx, middle, color)
                x = a + dx
            return y + h
        if kind == "job":
            j, color, right, action = data
            if action:
                self.button((i, j["id"]), 2 * dx, y + 1, w - 2 * dx, y + h - 1, action, FIELD)
            else:
                self.box(2 * dx, y + 1, w - 2 * dx, y + h - 1, FIELD)
            if j["pct"] is not None and j["state"] == "running":
                self.box(2 * dx, y + h - 3, 2 * dx + (w - 4 * dx) * j["pct"] / 100, y + h - 1, color)
            self.put(right, w - 3 * dx, middle, color, anchor="e")
            self.put(j["name"], 3 * dx, middle, color, "b", room=w - 7 * dx - self.fonts["n"].measure(right))
            return y + h
        text, color, right, action, bold = data
        if action:
            self.button((i, text), 2 * dx, y, w - 2 * dx, y + h, action)
        kind = "b" if bold else "n"
        room = w - 6 * dx
        if right:
            self.put(right, w - 3 * dx, middle, SOFT, anchor="e")
            room -= self.fonts["n"].measure(right) + dx
        self.put(text, 3 * dx, middle, color, kind, room=room)
        return y + h

    def size(self, w, h):
        w, h = round(w), round(h)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x, bottom = self.place.get("x"), self.place.get("bottom")
        if not all(isinstance(v, (int, float)) and -2**30 < v < 2**30 for v in (x, bottom)):
            x, bottom = sw - w - 24, sh - 64
        if windows.ON:
            if not on_monitor(round(x + w / 2), round(bottom - h / 2)):
                x, bottom = sw - w - 24, sh - 64
        else:
            x, bottom = max(0, min(x, sw - w)), max(h, min(bottom, sh))
        # Tk interprets a bare negative offset as distance from the right/bottom.
        wanted = f"{w}x{h}+{round(x)}+{round(bottom - h)}"
        if wanted != getattr(self, "shape", None) or self.moved:
            self.shape, self.moved = wanted, False
            self.root.geometry(wanted)
