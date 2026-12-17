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
        self.grab, self.moved = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(), self.at(e)), False

    def drag(self, e):
        if self.grab:
            x, y, left, top, _ = self.grab
            if self.moved or abs(e.x_root - x) + abs(e.y_root - y) > 6:
                self.moved = True
                self.root.geometry(f"+{left + e.x_root - x}+{top + e.y_root - y}")

    def release(self, e):
        grab, self.grab = self.grab, None
        if not grab:
            return
        if self.moved:
            # The frog grows from its bottom edge: remember that one.
            self.place = dict(x=self.root.winfo_x(), bottom=self.root.winfo_y() + self.root.winfo_height())
            return store.write(store.home() / "window.json", self.place) if self.live else None
        key = self.at(e)
        if key is not None and key == grab[4]:
            self.hot[key][4]()

    def move(self, e):
        key = self.at(e)
        if key != self.hover:
            self.hover = key
            self.c.configure(cursor="hand2" if key is not None else "")
            self.draw()

    def menu(self, e):
        m = tk.Menu(self.root, tearoff=False, bg=BG, fg=TEXT, activebackground=ACTIVE, activeforeground=TEXT,
                    font=self.fonts["n"])
        m.add_command(label=t("minimize"), command=self.shrink)
        m.add_command(label=t("quit"), command=self.close)
        m.tk_popup(e.x_root, e.y_root)

    def shrink(self):
        self.small = not self.small
        self.draw()

    def close(self):
        self.stop.set()
        if self.live:
            self.drop.close()
        if self.server:
            close_server(self.server)
        self.root.destroy()
