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
            self.hints.append((x, y - self.dy / 2, x + room, y + self.dy / 2, text))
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

    def mood(self, now):
        if self.server and self.server.review.state == "recording":
            return "listen", AMBER
        if self.questions:
            return "later", AMBER
        states = {j["state"] for j in self.jobs if not j["stale"]}
        if "error" in states:
            return "check", RED
        if "running" in states:
            return "work", GREEN
        if (self.message and now < self.until) or "ok" in states:
            return "done", GREEN
        return ("quiet", SOFT) if store.config()["focus"] else ("ready", GREEN)

    def requested_face(self, now):
        mood, _ = self.mood(now)
        if mood == "listen":
            return ("  (O)_(O) ))", " (   o   ) ", *frog.BODY)
        if self.questions or self.mode:
            return frog.lines("ask")
        if mood in ("check", "work", "done"):
            return frog.lines({"check": "sad", "work": "work", "done": "happy"}[mood])
        if self.tab:
            return frog.lines("awake")
        if mood == "quiet" or getattr(self, "visual", {}).get("still"):
            return frog.lines("sleep")
        return frog.idle(now - self.born)

    def draw(self):
        if self.grab and self.moved and not self.resizing:
            return
        self.c.delete("all")
        self.hot, self.hints = {}, []
        if self.small:
            self.draw_mini()
            return
        self.build()
        self.layout()
        self.header()
        y = self.start_y
        for i in range(self.offset, min(len(self.rows), self.offset + self.visible)):
            kind, data = self.rows[i]
            y = self.draw_row(i, kind, data, y)
        if self.limit:
            self.scrollbar()
        self.footer()
        self.outline()
        self.size(self.w, self.h)

    def draw_mini(self):
        self.entry.place_forget()
        mood, color = self.mood(time.monotonic())
        text = self.face()[0].strip()
        running = next((j for j in self.jobs if j["state"] == "running" and j["pct"] is not None), None)
        if running:
            text += f" {running['pct']:.0f}%"
        elif mood in ("check", "later", "listen"):
            text += " " + t("shell_" + mood)
        w, h = (len(text) + 4) * self.dx, round(2.4 * self.dy)
        self.button("grow", 0, 0, w - 1, h - 1, self.shrink, FIELD, LINE)
        self.put(text, w / 2, h / 2, color, "b", "center")
        self.size(w, h)

    def layout(self):
        loc = (self.mode, self.tab, self.page, self.value.get())
        if loc != self.location:
            self.offset, self.key_focus, self.location = 0, None, loc
        dx, dy = self.dx, self.dy
        self.start_y = round(8.4 * dy)
        fixed = self.start_y + round(3.6 * dy)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        wide = self.visual["width"] or 76 * dx
        high = self.visual["height"] or fixed + 15 * self.row
        self.w = min(sw - 30, max(COLS * dx, wide) if self.expanded else COLS * dx)
        height = max(fixed + 4 * self.row, high) if self.expanded else fixed + len(self.rows) * self.row
        self.h = min(sh - 90, height)
        self.visible = max(1, (self.h - fixed) // self.row)
        self.limit = max(0, len(self.rows) - self.visible)
        self.offset = min(self.offset, self.limit)

    def header(self):
        dx, dy, w = self.dx, self.dy, self.w
        mood, color = self.mood(time.monotonic())
        self.box(0, 0, w, 5.7 * dy, FIELD)
        self.box(dx, 0.75 * dy, dx + 3, 5 * dy, color)
        for i, line in enumerate(self.face()):
            self.put(line, 2 * dx, (1.3 + i) * dy, color, "b")
        self.put("G R I N", 16 * dx, 1.2 * dy, GREEN, "b")
        self.put(t("shell_" + mood), 25 * dx, 1.2 * dy, color)
        self.put(datetime.now().strftime("%H:%M"), w - 8 * dx, 1.2 * dy, SOFT, anchor="e")
        self.button("small", w - 6 * dx, 0.3 * dy, w - dx, 2.1 * dy, self.shrink, FIELD)
        self.put("[-]", w - 3.5 * dx, 1.2 * dy, SOFT, anchor="center")
        now = cartridge.active()
        self.put(now[1]["name"] if now else t("shell_hint"), 16 * dx, 2.65 * dy, SOFT, room=w - 18 * dx)
        controls = [("home", self.home, "shell_home"), ("prefs", self.preferences, "shell_preferences"),
                    ("size", self.compact if self.expanded else self.expand,
                     "shell_compact" if self.expanded else "shell_expand")]
        x = 16 * dx
        for key, action, label in controls:
            name = t(label)
            end = x + (len(name) + 2) * dx
            self.button(key, x, 3.5 * dy, end, 5.25 * dy, action, ACTIVE if key == "home" else BG, LINE)
            self.put(name, x + dx, 4.38 * dy, GREEN if key == "home" else TEXT, "b")
            x = end + dx
        y, wide = 5.95 * dy, (w - 4 * dx) / len(TABS)
        for i, name in enumerate(TABS):
            x, on = 2 * dx + i * wide, self.tab == name
            self.button(name, x, y, x + wide, y + self.row, lambda n=name: self.open(n), ACTIVE if on else BG)
            self.box(x, y + self.row - 2, x + wide, y + self.row, GREEN if on else LINE)
            self.put(t(name), x + wide / 2, y + self.row / 2, GREEN if on else SOFT, "b" if on else "n", "center")

    def scrollbar(self):
        x, end = self.w - self.dx, self.start_y + self.visible * self.row
        for key, y, arrow, direction in (("up", self.start_y, "^", -1), ("down", end - self.row, "v", 1)):
            self.button(key, x - self.dx, y, self.w, y + self.row, lambda d=direction: self.scroll(d))
            self.put(arrow, x, y + self.row / 2, GREEN, "b", "center")
        unit = (self.visible - 2) * self.row / len(self.rows)
        top = self.start_y + self.row + unit * self.offset
        self.box(x - 2, top, x + 2, top + max(5, unit * self.visible), GREEN)

    def footer(self):
        dx, dy, w = self.dx, self.dy, self.w
        y = self.h - 3 * dy
        self.box(2 * dx, y, w - 2 * dx, y + 2.35 * dy, FIELD, GREEN if self.mode == "eject" else LINE)
        self.put("grin>", 3 * dx, y + 1.17 * dy, GREEN, "b")
        self.entry.place(x=9 * dx, y=round(y + 0.42 * dy), width=w - 16 * dx, height=round(1.5 * dy))
        self.button("palette", w - 6 * dx, y + 2, w - 2 * dx - 2, y + 2.35 * dy - 2, self.palette, FIELD)
        self.put("/", w - 4 * dx, y + 1.15 * dy, SOFT, "b", "center")
        if self.expanded:
            self.button("resize", w - 2 * dx, self.h - dy, w, self.h, None)
            for delta in (5, 9, 13):
                self.c.create_line(w - delta, self.h - 3, w - 3, self.h - delta, fill=SOFT)
            self.hints.append((w - 2 * dx, self.h - dy, w, self.h, t("shell_resize")))

    def outline(self):
        self.box(0, 0, self.w - 1, self.h - 1, "", LINE)
        if self.key_focus in self.hot:
            x, y, a, b, _ = self.hot[self.key_focus]
            self.c.create_rectangle(x, y, a, b, outline=GREEN, width=2)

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
        if 0 <= x < sw and 0 < bottom <= sh or not windows.ON:
            x, bottom = max(0, min(x, sw - w)), max(h, min(bottom, sh))
        # Tk interprets a bare negative offset as distance from the right/bottom.
        wanted = f"{w}x{h}+{round(x)}+{round(bottom - h)}"
        if wanted != getattr(self, "shape", None) or self.moved:
            self.shape, self.moved = wanted, False
            self.root.geometry(wanted)
