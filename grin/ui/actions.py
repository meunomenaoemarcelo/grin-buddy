"""What the clicks and commands do."""
from pathlib import Path
import threading
from tkinter import filedialog

from grin import asks, cartridge, i18n, review, store, watch
from grin.i18n import t
from grin.ui.home import Home
from grin.ui.theme import BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER, GREEN, AMBER, RED, COLS, TABS, PAGE, COMMANDS, LOW_DISK  # noqa: F401


def close_server(server):
    try:
        server.shutdown()
    finally:
        server.server_close()


class Actions(Home):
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
        elif self.mode in ("watches", "panels", "help", "tools"):
            return self.home()
        elif self.mode in ("eject", "history", "export", "preflight", "home"):
            self.mode, self.exported = None, None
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

    def show_preflight(self):
        self.tab, self.mode, self.page = "review", "preflight", 0
        self.draw()

    def choose_video(self):
        types = [(t("pf_video"), " ".join("*" + x for x in sorted(review.TYPES)))]
        path = filedialog.askopenfilename(parent=self.root, filetypes=types)
        if path:
            self.attempt(self.start_review, path)

    def start_review(self, path):
        if self.server:
            previous = self.server.review
            with previous.lock:
                if previous.state in ("recording", "transcribing", "saving"):
                    return self.say(t("review_busy"))
                server = review.serve(path, open_browser=False)
                previous.state = "closed"
            threading.Thread(target=close_server, args=(self.server,), daemon=True).start()
        else:
            server = review.serve(path, open_browser=False)
        self.server, self.tab, self.mode = server, "review", None
        self.draw()
        self.reopen_review()

    def reopen_review(self):
        if not self.server or not isinstance(self.server.url, str):
            return
        try:
            from grin.player import open_review
            open_review(self.root, self.server.url)
        except (ImportError, ValueError, OSError, RuntimeError):
            self.say(t("home_player_failed"), 10)

    def browser_review(self):
        import webbrowser
        from grin.player import check_url
        if self.server:
            try:
                if webbrowser.open(check_url(self.server.url)):
                    return
            except (ValueError, OSError, webbrowser.Error):
                pass
            self.say(t("home_browser_failed"), 8)

    def watch_folder(self):
        path = filedialog.askdirectory(parent=self.root)
        if path:
            path = str(Path(path))
            if not watch.local_folder(path):
                return self.say(t("bad_folder"))
            ok, _ = self.saved(store.update_config, lambda c: dict(
                export_folders=c["export_folders"] + [path] * (path not in c["export_folders"])))
            if ok:
                if self.mode != "watches":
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
                   "watch": self.watch_folder, "apps": self.show_apps, "focus": self.toggle_focus,
                   "language": self.toggle_language, "history": self.show_history, "export": self.show_export,
                   "tour": self.tour, "preflight": self.show_preflight,
                   "resolve": lambda: self.install_panel("legacy")}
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
