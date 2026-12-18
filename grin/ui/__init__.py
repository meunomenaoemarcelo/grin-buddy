"""The frog's window. It draws what the other modules say and passes your clicks back to them.

The window combines visual settings in shell.py with
rows.py (what to show), actions.py (what clicks do), notes.py (notes across cuts, exports, tour),
mouse.py and drawing.py. Colors live in theme.py.
"""
import logging
from queue import Empty, SimpleQueue
import threading
import time
import tkinter as tk
from tkinter import font

from grin import asks, progress, store, watch, windows
from grin.i18n import t
from grin.ui.theme import BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER, GREEN, AMBER, RED, COLS, TABS, PAGE, COMMANDS, LOW_DISK  # noqa: F401
from grin.ui.actions import Actions
from grin.ui.drawing import Drawing
from grin.ui.mouse import Mouse
from grin.ui.notes import Notes
from grin.ui.rows import Rows
from grin.ui.shell import Shell


class Window(Rows, Actions, Notes, Mouse, Drawing, Shell):
    def __init__(self, root, live=True):
        """live=False draws the window without timers, threads, hotkey or file drop (tests and screenshots)."""
        self.root, self.live = root, live
        root.title("GRIN")
        root.configure(bg=BG)
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        names = set(font.families(root))
        family = next((f for f in ("Cascadia Mono", "Cascadia Code", "Consolas", "Menlo", "DejaVu Sans Mono")
                       if f in names), "TkFixedFont")
        self.fonts = {k: font.Font(family=family, size=s, weight=w) for k, s, w in
                      (("n", 11, "normal"), ("b", 11, "bold"))}
        self.dx, self.dy = self.fonts["n"].measure("0"), self.fonts["n"].metrics("linespace")
        self.w, self.row = COLS * self.dx, round(1.8 * self.dy)
        self.c = tk.Canvas(root, bg=BG, highlightthickness=0, bd=0, width=self.w)
        self.c.pack(fill="both", expand=True)
        self.value = tk.StringVar()
        self.entry = tk.Entry(root, textvariable=self.value, bg=FIELD, fg=TEXT, font=self.fonts["n"], bd=0,
                              highlightthickness=0, insertbackground=GREEN, insertofftime=0, insertwidth=2,
                              selectbackground=LINE)
        self.value.trace_add("write", lambda *_: self.draw())
        self.entry.bind("<Return>", lambda e: self.submit())
        self.entry.bind("<Escape>", lambda e: self.escape())
        self.c.bind("<ButtonPress-1>", self.press)
        self.c.bind("<B1-Motion>", self.drag)
        self.c.bind("<ButtonRelease-1>", self.release)
        self.c.bind("<Motion>", self.move)
        self.c.bind("<Button-3>", self.menu)
        self.tab = self.mode = self.hover = self.grab = self.server = None
        self.message, self.until = "", 0
        self.small, self.page, self.moved = False, 0, False
        self.jobs, self.questions, self.known = [], [], {}
        self.events, self.stop = SimpleQueue(), threading.Event()
        self.born = time.monotonic()
        self.place = store.read(store.home() / "window.json")
        if not store.config()["setup_done"]:
            self.mode = "setup"
        self.setup_shell()
        self.refresh()
        if live:
            self.drop = windows.Drop(root)
            self.hotkey = store.config()["hotkey"]
            windows.hotkey(self.hotkey, self.events)
            watch.Watcher().start(self.stop)
            self.timer()

    # ---- state
    def refresh(self):
        self.auto_mini()
        self.jobs, self.questions = progress.items(), asks.pending()
        initial = not hasattr(self, "refreshed")
        self.refreshed = True
        quiet = store.config()["focus"]
        for j in self.jobs:
            before = self.known.get(j["id"])
            fast = not initial and before is None and j["source"] in ("blender", "handbrake", "obs")
            if self.live and (before == "running" or fast) and j["state"] != "running" and not quiet:
                title = "toast_ok" if j["state"] == "ok" else "toast_error"
                if j["source"] == "blender" and j["state"] == "error":
                    title = "cancelled"
                if j["source"] == "folder" and j["state"] == "ok":
                    title = "stable"
                if j["source"] == "obs":
                    title = "obs_stop" if j["state"] == "ok" else "obs_unload"
                windows.toast(t(title), j["name"])
            self.known[j["id"]] = j["state"]
        self.draw()

    def timer(self):
        try:
            self.poll()
        except Exception:
            logging.exception("GRIN window refresh failed")
        finally:
            self.root.after(800, self.timer)

    def poll(self):
        try:
            while True:
                if self.events.get_nowait() == "hotkey_taken":
                    key = self.hotkey
                    other = "ctrl+alt+shift+g"
                    if windows.parse_hotkey(key) == windows.parse_hotkey(other):
                        other = "ctrl+alt+shift+h"
                    self.say(t("hotkey_taken", key, other), 15)
                else:
                    self.show()
        except Empty:
            pass
        try:
            while True:
                self.load(self.drop.queue.get_nowait())
        except Empty:
            pass
        self.refresh()

    def show(self):
        self.override = self.automatic
        self.small = self.automatic = False
        self.draw()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.entry.focus_set()

    def say(self, text, seconds=5):
        self.message, self.until = text, time.monotonic() + seconds
        self.draw()


def main():
    windows.sharp()
    for name in ("progress", "asks", "cartridges", "reviews"):
        store.folder(name)
    root = tk.Tk()
    Window(root)
    root.mainloop()
