"""What the clicks and commands do."""
from pathlib import Path
import threading
from tkinter import filedialog

from grin import asks, cartridge, i18n, resolve_setup, review, store, watch
from grin.i18n import t
from grin.ui.theme import BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER, GREEN, AMBER, RED, COLS, TABS, PAGE, COMMANDS, LOW_DISK  # noqa: F401


class Actions:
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
        actions = {"load": self.choose_project, "eject": self.ask_eject, "review": self.choose_video,
                   "watch": self.watch_folder, "apps": self.show_apps, "focus": self.toggle_focus,
                   "language": self.toggle_language,
                   "resolve": lambda: self.attempt(lambda: (resolve_setup.install(), self.say(t("resolve_ok"), 20)))}
        if name in actions:
            actions[name]()

    def show_apps(self):
        self.mode = "apps"
        self.draw()

    def toggle_focus(self):
        on = not store.config()["focus"]
        store.configure(focus=on)
        self.say(t("focus_on" if on else "focus_off"), 3)

    def toggle_language(self):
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
