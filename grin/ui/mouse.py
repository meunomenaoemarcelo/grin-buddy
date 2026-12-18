"""Dragging, clicking and the right-click menu."""
import tkinter as tk

from grin import store
from grin.i18n import t
from grin.ui.actions import close_server
from grin.ui.theme import BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER, GREEN, AMBER, RED, COLS, TABS, PAGE, COMMANDS, LOW_DISK  # noqa: F401


class Mouse:
    # ---- mouse
    def at(self, e):
        return next((k for k, (x, y, a, b, _) in reversed(self.hot.items()) if x <= e.x < a and y <= e.y < b), None)

    def press(self, e):
        self.hide_tip()
        self.resizing = self.at(e) == "resize"
        if self.resizing:
            self.original = self.w, self.h
        self.grab, self.moved = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(), self.at(e)), False

    def drag(self, e):
        if self.resizing:
            return self.resize(e)
        if self.grab:
            x, y, left, top, _ = self.grab
            if self.moved or abs(e.x_root - x) + abs(e.y_root - y) > 6:
                self.moved = True
                self.root.geometry(f"+{left + e.x_root - x}+{top + e.y_root - y}")

    def release(self, e):
        grab, self.grab = self.grab, None
        if self.resizing:
            self.resizing = False
            self.visual.update(width=self.w, height=self.h)
            self.save_visual()
            if self.live:
                store.write(store.home() / "window.json", self.place)
            return
        if not grab:
            return
        if self.moved:
            # The frog grows from its bottom edge: remember that one.
            self.place = dict(x=self.root.winfo_x(), bottom=self.root.winfo_y() + self.root.winfo_height())
            return store.write(store.home() / "window.json", self.place) if self.live else None
        key = self.at(e)
        if key is not None and key == grab[4]:
            self.hot[key][4]()

    def scroll(self, amount):
        self.hide_tip()
        self.offset = min(self.limit, max(0, self.offset + amount))
        self.key_focus = self.hover = None
        self.draw()
        return "break"

    def unselect(self, event=None):
        if self.key_focus is not None:
            self.key_focus = None
            self.draw()

    def step(self, direction):
        keys = [key for key in self.hot if key != "resize"]
        if self.key_focus in keys:
            index = keys.index(self.key_focus) + direction
            if 0 <= index < len(keys):
                self.key_focus = keys[index]
            else:
                self.entry.focus_set()
                self.key_focus = None
        else:
            self.c.focus_set()
            self.key_focus = keys[0 if direction > 0 else -1]
        self.draw()
        return "break"

    def activate(self, event=None):
        if self.key_focus in self.hot:
            self.hot[self.key_focus][4]()
        return "break"

    def hide_tip(self):
        if self.tip_timer:
            self.root.after_cancel(self.tip_timer)
            self.tip_timer = None
        if self.tooltip:
            self.tooltip.destroy()
            self.tooltip = None
        self.tip_text = None

    def leave(self, event):
        self.hide_tip()
        if self.hover is not None:
            self.hover = None
            self.draw()

    def tip(self, text, x, y):
        self.tip_timer = None
        top = self.tooltip = tk.Toplevel(self.root, bg=LINE)
        top.withdraw()
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        tk.Label(top, text=text, justify="left", wraplength=min(640, self.root.winfo_screenwidth() - 40),
                 font=self.fonts["n"], bg=FIELD, fg=TEXT, padx=10, pady=6).pack(padx=1, pady=1)
        top.update_idletasks()
        if x >= 0:
            x = min(x, self.root.winfo_screenwidth() - top.winfo_reqwidth() - 8)
        if y + top.winfo_reqheight() + 30 > self.root.winfo_screenheight():
            y -= top.winfo_reqheight() + 30
        top.geometry(f"+{x}+{y + 20}")
        top.deiconify()

    def move(self, e):
        key = self.at(e)
        if key != self.hover:
            self.hover = key
            cursor = "sizing" if key == "resize" else "hand2" if key is not None else ""
            self.c.configure(cursor=cursor)
            self.draw()
        text = next((label for x, y, a, b, label in self.hints if x <= e.x < a and y <= e.y < b), None)
        if text != getattr(self, "tip_text", None):
            self.hide_tip()
            if text:
                self.tip_text = text
                self.tip_timer = self.root.after(400, self.tip, text, e.x_root, e.y_root)

    def resize(self, e):
        x, y, left, top, _ = self.grab
        w, h = self.original
        self.visual.update(width=w + e.x_root - x, height=h + e.y_root - y)
        self.layout()
        self.place = dict(x=left, bottom=top + self.h)
        self.draw()

    def menu(self, e):
        m = tk.Menu(self.root, tearoff=False, bg=BG, fg=TEXT, activebackground=ACTIVE, activeforeground=TEXT,
                    font=self.fonts["n"])
        m.add_command(label=t("minimize"), command=self.shrink)
        m.add_command(label=t("quit"), command=self.close)
        m.tk_popup(e.x_root, e.y_root)

    def shrink(self):
        self.override, self.automatic = self.automatic, False
        self.small = not self.small
        self.draw()

    def close(self):
        self.hide_tip()
        self.stop.set()
        if self.live:
            self.drop.close()
        if self.server:
            close_server(self.server)
        self.root.destroy()
