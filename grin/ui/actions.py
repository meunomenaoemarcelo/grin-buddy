"""What the clicks and commands do."""
from pathlib import Path
import threading
from tkinter import filedialog

from grin import asks, cartridge, i18n, resolve_setup, review, store, watch
from grin.i18n import t
from grin.ui.theme import BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER, GREEN, AMBER, RED, COLS, TABS, PAGE, COMMANDS, LOW_DISK  # noqa: F401


def close_server(server):
    try:
        server.shutdown()
    finally:
        server.server_close()


class Actions:
    # ---- actions
    def attempt(self, action, *values):
        """Run action; on failure say why and return None."""
        return self.saved(action, *values)[1]

    def saved(self, action, *values):
        """(True, result) or (False, None) after saying why it failed."""
        try:
            return True, action(*values)
        except store.Busy:
            self.say(t("busy"), 8)
        except (ValueError, OSError) as e:
            self.say(str(e), 8)
        return False, None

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
            active = cartridge.active()
            self.say(t("inserted", active[1]["name"]) if active else t("empty_1"), 3)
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
        if self.saved(cartridge.eject)[0]:
            self.mode = None
            self.value.set("")
            self.say(t("ejected"), 3)

    def choose_video(self):
        types = [("Video", " ".join("*" + x for x in sorted(review.TYPES)))]
        path = filedialog.askopenfilename(parent=self.root, filetypes=types)
        if path:
            self.attempt(self.start_review, path)

    def start_review(self, path):
        if self.server:
            previous = self.server.review
            with previous.lock:
                if previous.state in ("recording", "transcribing", "saving"):
                    return self.say(t("review_busy"))
                server = review.serve(path)
                previous.state = "closed"
            threading.Thread(target=close_server, args=(self.server,), daemon=True).start()
        else:
            server = review.serve(path)
        self.server, self.tab = server, "review"
        self.draw()

    def open_timeline(self):
        import webbrowser
        from grin.timeline import server
        if not self.timeline:
            self.timeline = server.serve(open_browser=False)
        webbrowser.open(self.timeline.url)

    def watch_folder(self):
        path = filedialog.askdirectory(parent=self.root)
        if path:
            path = str(Path(path))
            if not watch.local_folder(path):
                return self.say(t("bad_folder"))
            ok, _ = self.saved(store.update_config, lambda c: dict(
                export_folders=c["export_folders"] + [path] * (path not in c["export_folders"])))
            if ok:
                self.end_setup()
                self.say(t("folder_added", path))

    def end_setup(self):
        ok, _ = self.saved(lambda: store.configure(setup_done=True))
        if ok:
            self.mode = None
            self.draw()

    def command(self, name, text=""):
        if self.mode == "eject":
            self.mode = None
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
                   "timeline": lambda: self.attempt(self.open_timeline),
                   "watch": self.watch_folder, "apps": self.show_apps, "focus": self.toggle_focus,
                   "language": self.toggle_language,
                   "resolve": lambda: self.attempt(lambda: (resolve_setup.install(), self.say(t("resolve_ok"), 20)))}
        if name in actions:
            actions[name]()

    def show_apps(self):
        self.mode = "apps"
        self.draw()

    def toggle_focus(self):
        ok, _ = self.saved(store.update_config, lambda c: dict(focus=not c["focus"]))
        if ok:
            self.say(t("focus_on" if store.config()["focus"] else "focus_off"), 3)

    def toggle_language(self):
        # i18n.language() resolves "" (automatic) to the system language, so read it inside the lock too.
        self.attempt(store.update_config, lambda c: dict(language="en" if i18n.language() == "pt" else "pt"))
        self.draw()

    def submit(self):
        typed = self.value.get().strip()
        if self.mode == "eject" and not typed.startswith("/"):
            if typed:
                try:
                    cartridge.note("stopped", typed)
                except (ValueError, OSError) as e:    # keep the cartridge in, so the note can be saved again
                    return self.say(t("busy") if isinstance(e, store.Busy) else str(e), 8)
            return self.eject()
        if not typed:
            return
        name, _, rest = typed.removeprefix("/").partition(" ")
        match = [c for c in COMMANDS if c.startswith(name.lower())] if typed.startswith("/") else []
        if match:
            self.command(match[0], rest.strip())
        else:
            self.say(t("unknown"))
