"""The frog's window. It draws what the other modules say and passes your clicks back to them."""
from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
import shutil
import textwrap
import threading
import time
import tkinter as tk
from tkinter import filedialog, font

from grin import adapters, apps, asks, cartridge, frog, i18n, progress, resolve_setup, review, store, watch, windows
from grin.i18n import t

BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER = "#0c1110", "#e6eee9", "#a9bbb2", "#364c43", "#17211e", "#1b3529", "#20362d"
GREEN, AMBER, RED = "#79dfa4", "#ffcc78", "#ff9993"
COLS, TABS, PAGE = 50, ("now", "project", "review"), 9
COMMANDS = ("next", "decided", "stopped", "load", "eject", "review", "watch", "apps", "resolve", "focus", "language")
LOW_DISK = 10


class Window:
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
                      (("n", 10, "normal"), ("b", 10, "bold"), ("clock", 19, "bold"))}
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
        self.refresh()
        if live:
            self.drop = windows.Drop(root)
            self.hotkey = store.config()["hotkey"]
            windows.hotkey(self.hotkey, self.events)
            watch.Watcher().start(self.stop)
            self.timer()

    # ---- state
    def refresh(self):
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
        self.root.after(800, self.timer)

    def show(self):
        self.small = False
        self.draw()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.entry.focus_set()

    def say(self, text, seconds=5):
        self.message, self.until = text, time.monotonic() + seconds
        self.draw()

    # ---- what is on screen: rows of (kind, data)
    def line(self, text, color=TEXT, right="", action=None, bold=False):
        self.rows.append(("line", (text, color, right, action, bold)))

    def words(self, text, color=SOFT, bold=False):
        for part in textwrap.wrap(str(text), COLS - 7)[:4]:
            self.line(part, color, bold=bold)

    def buttons(self, *options):
        group, used = [], 0
        for name, action, color in options:
            size = len(name) + 3
            if group and used + size > COLS - 4:
                self.rows.append(("buttons", group))
                group, used = [], 0
            group.append((name, action, color))
            used += size
        self.rows.append(("buttons", group))

    def build(self):
        self.rows = []
        typed = self.value.get()
        if self.message and time.monotonic() < self.until:
            self.words(self.message, GREEN)
        if typed.startswith("/"):
            for name in COMMANDS:
                if name.startswith(typed[1:].split(" ")[0]):
                    self.line("/" + name, GREEN, t("c_" + name), lambda n=name: self.command(n))
            return
        if self.mode in ("apps", "select_apps", "profiles", "profile"):
            return self.app_rows()
        if self.mode == "setup":
            self.line(t("welcome"), GREEN, bold=True)
            self.words(t("app_scope"))
            self.buttons((t("lookup"), self.find_apps, GREEN), (t("manual_apps"), lambda: self.find_apps(True), TEXT))
            self.words(t("setup_1"), TEXT)
            self.words(t("setup_2"))
            return self.buttons((t("choose"), self.watch_folder, GREEN), (t("skip"), self.end_setup, SOFT))
        if self.mode == "eject":
            self.line(t("where"), TEXT, bold=True)
            self.words(t("where_hint"))
            return self.buttons((t("eject_anyway"), self.eject, TEXT), (t("cancel"), self.escape, SOFT))
        if self.questions and self.tab in (None, "now"):
            q = self.questions[0]
            more = t("more", len(self.questions) - 1) if len(self.questions) > 1 else ""
            self.line(t("sent_by", q.get("source", "agent")), AMBER, more)
            self.words(q["question"], TEXT, True)
            self.words(q.get("detail", ""))
            self.buttons(*((o, lambda o=o: self.answer(q["id"], o), GREEN if i == 0 else TEXT)
                           for i, o in enumerate(q["options"])))
        getattr(self, "tab_" + (self.tab or "rest"))()

    def profiles(self, page=0, key=None):
        self.mode = "profile" if key else "profiles"
        self.page, self.profile = page, key
        self.draw()

    def profile_rows(self):
        folders = watch.subscriptions()
        key = self.profile
        if key:
            self.line(adapters.REGISTRY[key].name, GREEN, bold=True)

            def disable():
                watch.subscribe(key)
                self.draw()

            if key in folders:
                self.words(folders[key])
                self.buttons((t("stop_folder"), lambda: self.attempt(disable), AMBER))

            def choose():
                path = filedialog.askdirectory(parent=self.root)
                if path:
                    self.attempt(watch.subscribe, key, path)
                    self.draw()

            def export():
                path = adapters.export_latest(key)
                self.say(str(path), 12)

            self.buttons((t("choose"), choose, GREEN), (t("new_sheet"), lambda: self.attempt(export), TEXT))
            return self.buttons((t("profiles"), lambda: self.profiles(self.page), SOFT))
        keys = sorted(adapters.REGISTRY, key=lambda k: adapters.REGISTRY[k].name)
        start = self.page * 5
        for k in keys[start:start + 5]:
            self.line(adapters.REGISTRY[k].name, GREEN if k in folders else TEXT,
                      ">", lambda k=k: self.profiles(self.page, k))
        count = (len(keys) + 4) // 5
        self.buttons(("<", lambda: self.profiles((self.page - 1) % count), TEXT),
                     (f"{self.page + 1}/{count} >", lambda: self.profiles((self.page + 1) % count), TEXT),
                     (t("c_apps"), lambda: self.command("apps"), SOFT))

    def app_rows(self):
        if self.mode in ("profiles", "profile"):
            return self.profile_rows()
        enabled = adapters.choices()
        self.buttons((t("profiles"), self.profiles, GREEN))
        if self.mode == "apps":
            for key in adapters.NAMES:
                if key in enabled:
                    self.line(t("app_" + key), GREEN, t("disable"), lambda k=key: self.disable_app(k))
            self.words(t("app_scope"))
            self.buttons((t("lookup"), self.find_apps, GREEN),
                         (t("manual_apps"), lambda: self.find_apps(True), TEXT))
        else:
            if self.found:
                self.words(t("found_profiles", ", ".join(self.found)), GREEN)
            if self.offered:
                self.line(t("optional_apps"))
            if self.missing_cli:
                self.words(t("no_cli"), AMBER)
            if not self.offered and not self.found:
                self.words(t("no_adapters"))
            for key in self.offered:
                if key in enabled:
                    self.line(t("app_" + key), GREEN, t("disable"), lambda k=key: self.disable_app(k))
                else:
                    box = "[x] " if key in self.selected else "[ ] "
                    self.line(box + t("app_" + key), TEXT, action=lambda k=key: self.toggle_app(k))
            if "blender" in self.offered:
                self.words(t("bridge"))
            if self.selected:
                self.buttons((t("enable_apps"), self.enable_apps, GREEN))
        self.buttons((t("skip"), self.leave_apps, SOFT))

    def find_apps(self, manual=False):
        detected = [] if manual else apps.detect()
        self.missing_cli = "HandBrake" in detected and "HandBrakeCLI" not in detected
        self.offered = [k for k, name in adapters.NAMES.items() if manual or name in detected]
        self.found = [spec.name for spec in adapters.REGISTRY.values() if spec.name in detected]
        if "HandBrakeCLI" in detected:
            self.found.append("HandBrakeCLI")
        self.selected = set()
        self.mode = "select_apps"
        self.draw()

    def toggle_app(self, key):
        self.selected.symmetric_difference_update({key})
        self.draw()

    def disable_app(self, key):
        adapters.save(adapters.choices() - {key})
        self.draw()

    def enable_apps(self):
        adapters.save(adapters.choices() | self.selected)
        self.leave_apps()

    def leave_apps(self):
        self.mode = None if store.config()["setup_done"] else "setup"
        self.draw()

    def job(self, j, action=None):
        color = {"running": GREEN, "ok": GREEN, "error": RED}[j["state"]]
        if j["stale"]:
            color, right = AMBER, t("stale", progress.duration(time.time() - j["updated"]))
        elif j["state"] == "running":
            right = f"{j['pct']:.0f}%" if j["pct"] is not None else t("since", progress.duration(time.time() - j["started"]))
            if j["source"] in ("handbrake", "obs") and j["step"]:
                right = j["step"] + " " + right
            if j["eta"] and self.tab == "now":
                right += "  " + t("left", progress.duration(j["eta"]))
        else:
            right = t("done" if j["state"] == "ok" else "failed")
            if j["source"] == "blender" and j["state"] == "error":
                right = t("cancelled")
            if j["source"] in ("folder", "obs") and j["step"]:
                right = j["step"]
        self.rows.append(("job", (j, color, right, action)))

    def tab_rest(self):
        if self.jobs and not self.questions:
            first = next((j for j in self.jobs if j["state"] == "error"), self.jobs[0])
            self.job(first, lambda: self.open("now"))

    def tab_now(self):
        for j in self.jobs[:6]:
            self.job(j)
            if j["state"] == "error" and j["step"]:
                self.words(j["step"][:120])
        ended = [j["id"] for j in self.jobs if j["state"] != "running" or j["stale"]]
        low = []
        for base in {Path(p).anchor for p in [str(store.home()), *store.config()["export_folders"]]}:
            try:
                free = shutil.disk_usage(base).free / 1e9
            except OSError:
                continue
            if free < LOW_DISK:
                low.append((base, free))
        for base, free in low:
            self.line(t("free", base.rstrip("\\/") or "/", f"{free:.1f}"), AMBER)
        if ended:
            self.buttons((t("dismiss"), lambda: [progress.dismiss(i) for i in ended] and self.refresh(), SOFT))
        if not self.jobs and not low and not self.questions:
            self.line(t("nothing"), SOFT)

    def tab_project(self):
        now = cartridge.active()
        if now:
            d = now[1]
            self.line(d["name"], GREEN, bold=True)
            if not Path(d["folder"]).is_dir():
                self.words(t("missing") + ": " + d["folder"], AMBER)
            current = cartridge.current_project(d)
            if current:
                self.words(f"{t('file')} · {current.name}")
            for key in ("stopped", "next"):
                if d[key]:
                    self.words(f"{t(key)} · {d[key]}", TEXT)
            if d["decisions"]:
                self.words(f"{t('decided')} · {d['decisions'][-1]['text']}", TEXT)
            options = [(t("open_folder"), lambda: self.attempt(cartridge.open_path, d["folder"]), GREEN)]
            if current:
                options.append((t("open_project"), lambda: self.attempt(cartridge.open_path, current), GREEN))
            self.buttons(*options, (t("eject"), self.ask_eject, SOFT))
        else:
            self.line(t("empty_1"), TEXT)
            self.words(t("empty_2" if windows.ON else "empty_2b"))
            self.buttons((t("choose"), self.choose_project, GREEN))
        others = [(f, d) for f, d in cartridge.every() if not now or d["id"] != now[1]["id"]]
        if others:
            self.line(t("others"), SOFT)
        for file, d in others[:4]:
            self.line(d["name"], TEXT, ">", lambda f=file: self.load(str(f)))

    def tab_review(self):
        self.words(t("review_1"), TEXT)
        self.words(t("review_2"))
        options = [(t("pick_video"), self.choose_video, GREEN)]
        if self.server:
            self.line(t("review_open"), GREEN, self.server.review.video.name[:18])
            import webbrowser
            options.append((t("open_review"), lambda: webbrowser.open(self.server.url), TEXT))
        last = review.latest()
        if last:
            self.line(t("last_review"), SOFT, t("notes", len(last.get("notes", []))))
            options.append((t("open_notes"), lambda: self.attempt(cartridge.open_path, last["folder"]), TEXT))
        if not review.has_whisper():
            self.words(t("no_whisper"), AMBER)
        self.buttons(*options)

    # ---- actions
    def attempt(self, action, *values):
        try:
            return action(*values)
        except (ValueError, OSError) as e:
            self.say(str(e), 8)

    def open(self, tab):
        self.tab = None if self.tab == tab else tab
        self.page = 0
        self.mode = None
        self.draw()

    def escape(self):
        if self.value.get():
            self.value.set("")
        elif self.mode in ("apps", "select_apps", "profiles", "profile"):
            return self.leave_apps()
        elif self.mode == "eject":
            self.mode = None
        elif self.mode != "setup":
            self.tab = None
        self.draw()

    def answer(self, id, option):
        self.attempt(asks.answer, id, option)
        self.refresh()

    def load(self, path):
        def go():
            if Path(path).suffix.lower() in review.TYPES:
                return self.start_review(path)
            cartridge.insert(cartridge.create(path))
            self.tab, self.mode = "project", None
            self.say(t("inserted", cartridge.active()[1]["name"]), 3)
        self.attempt(go)

    def choose_project(self):
        path = filedialog.askdirectory(parent=self.root)
        if path:
            self.load(str(Path(path)))

    def ask_eject(self):
        if not cartridge.active():
            return self.say(t("empty_1"))
        self.mode = "eject"
        self.value.set("")
        self.entry.focus_set()
        self.draw()

    def eject(self):
        cartridge.eject()
        self.mode = None
        self.say(t("ejected"), 3)

    def choose_video(self):
        types = [("Video", " ".join("*" + x for x in sorted(review.TYPES)))]
        path = filedialog.askopenfilename(parent=self.root, filetypes=types)
        if path:
            self.attempt(self.start_review, path)

    def start_review(self, path):
        server = review.serve(path)
        if self.server and self.server.review.state not in ("recording", "transcribing"):
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        self.server, self.tab = server, "review"
        self.draw()

    def watch_folder(self):
        path = filedialog.askdirectory(parent=self.root)
        if path:
            path = str(Path(path))
            if not watch.local_folder(path):
                return self.say(t("bad_folder"))
            folders = store.config()["export_folders"]
            store.configure(export_folders=folders + [path] * (path not in folders))
            self.end_setup()
            self.say(t("folder_added", path))

    def end_setup(self):
        store.configure(setup_done=True)
        self.mode = None
        self.draw()

    def command(self, name, text=""):
        kinds = {"next": "next", "decided": "decision", "stopped": "stopped"}
        if name in kinds:
            if not text:
                self.value.set(f"/{name} ")
                self.entry.icursor("end")
                self.entry.focus_set()
                return
            self.value.set("")
            self.attempt(lambda: (cartridge.note(kinds[name], text), self.say(t("saved"), 3)))
            return
        self.value.set("")
        if name == "load":
            self.choose_project()
        elif name == "eject":
            self.ask_eject()
        elif name == "review":
            self.choose_video()
        elif name == "watch":
            self.watch_folder()
        elif name == "apps":
            self.mode = "apps"
            self.draw()
        elif name == "resolve":
            self.attempt(lambda: (resolve_setup.install(), self.say(t("resolve_ok"), 20)))
        elif name == "focus":
            on = not store.config()["focus"]
            store.configure(focus=on)
            self.say(t("focus_on" if on else "focus_off"), 3)
        elif name == "language":
            store.configure(language="en" if i18n.language() == "pt" else "pt")
            self.draw()

    def submit(self):
        typed = self.value.get().strip()
        if self.mode == "eject":
            if typed:
                self.attempt(cartridge.note, "stopped", typed)
            self.value.set("")
            return self.eject()
        if not typed:
            return
        name, _, rest = typed.removeprefix("/").partition(" ")
        match = [c for c in COMMANDS if c.startswith(name.lower())] if typed.startswith("/") else []
        if match:
            self.command(match[0], rest.strip())
        else:
            self.say(t("unknown"))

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
        self.root.destroy()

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
        if self.server and self.server.review.state == "recording":
            return frog.lines("work")
        if self.questions or self.mode:
            return frog.lines("ask")
        if self.message and time.monotonic() < self.until:
            return frog.lines("happy")
        states = {j["state"] for j in self.jobs if not j["stale"]}
        for state, name in (("error", "sad"), ("running", "work"), ("ok", "happy")):
            if state in states:
                return frog.lines(name)
        if self.tab or store.config()["focus"]:
            return frog.lines("awake")
        return frog.idle(time.monotonic() - self.born)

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
        if not isinstance(x, (int, float)) or not isinstance(bottom, (int, float)):
            x, bottom = sw - w - 24, sh - 64
        elif not windows.ON:    # several screens may sit at negative positions on Windows
            x, bottom = min(max(0, x), sw - w), min(max(h, bottom), sh)
        wanted = f"{w}x{h}{round(x):+d}{round(bottom - h):+d}"
        if wanted != getattr(self, "shape", None) or self.moved:
            self.shape, self.moved = wanted, False
            self.root.geometry(wanted)


def main():
    windows.sharp()
    for name in ("progress", "asks", "cartridges", "reviews"):
        store.folder(name)
    root = tk.Tk()
    Window(root)
    root.mainloop()
