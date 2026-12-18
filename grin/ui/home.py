"""Task menu and explicit, optional connections to editors."""
from tkinter import TclError, messagebox, simpledialog

from grin import cartridge, resolve_setup, store
from grin.i18n import t
from grin.ui.theme import AMBER, GREEN, RED, SOFT, TEXT


class Home:
    def home(self):
        self.small = False
        self.tab, self.mode, self.page = None, "home" if self.questions else None, 0
        self.value.set("")
        self.draw()

    def home_rows(self):
        first = self.mode == "setup"
        self.line(t("welcome" if first else "home_title"), GREEN, bold=True)
        if first:
            self.words(t("home_first"))
        project = cartridge.active()
        self.buttons((t("home_review"), self.choose_video, RED))
        self.line(t("home_check"), TEXT, ">", self.show_preflight)
        self.line(t("home_continue" if project else "home_project"), TEXT, ">", lambda: self.open("project"))
        self.line(t("home_watch"), TEXT, ">", self.show_watches)
        if project:
            self.line(t("history_title"), AMBER, ">", self.show_history)
        self.buttons((t("home_more"), self.more_actions, GREEN), (t("setup_tour"), self.tour, TEXT))

    def more_actions(self):
        self.mode = "tools"
        self.draw()

    def tools_rows(self):
        self.line(t("home_tools"), GREEN, bold=True)
        self.line(t("history_title"), TEXT, ">", self.show_history)
        self.line(t("export_title"), TEXT, ">", self.show_export)
        self.line(t("home_panels"), TEXT, ">", self.show_panels)
        self.line(t("home_apps"), TEXT, ">", self.show_apps)
        self.buttons((t("home_help"), self.home_help, GREEN), (t("home_language"), self.toggle_language, TEXT),
                     (t("back"), self.home, SOFT))
        if not store.config()["setup_done"]:
            self.buttons((t("home_ready"), self.end_setup, SOFT))

    def home_help(self):
        self.mode = "help"
        self.draw()

    def help_rows(self):
        self.line(t("home_help"), GREEN, bold=True)
        self.words(t("home_how"))
        self.words(t("home_local"))
        self.words(t("home_keys"))
        quiet = store.config()["focus"]
        self.buttons((t("home_loud" if quiet else "home_quiet"), self.toggle_focus, TEXT),
                     (t("shell_preferences"), self.preferences, TEXT))
        self.buttons((t("setup_tour"), self.tour, GREEN), (t("back"), self.more_actions, SOFT))

    def project_note(self, kind):
        key = "decided" if kind == "decision" else kind
        now = cartridge.active()
        if not now:
            return self.say(t("empty_1"))
        content = simpledialog.askstring("GRIN", t("home_" + key), initialvalue=now[1].get(kind, ""),
                                         parent=self.root)
        if content is None:
            return
        current = cartridge.active()
        if not current or now[0] != current[0]:
            return self.say(t("home_changed"))
        if not content.strip() or len(content) > 500:
            return self.say(t("home_limit"))
        if self.saved(cartridge.note, kind, content)[0]:
            self.say(t("saved"), 3)

    def show_watches(self):
        self.mode = "watches"
        self.draw()

    def watches_rows(self):
        self.line(t("home_watch"), GREEN, bold=True)
        self.words(t("home_stable"))
        self.buttons((t("choose"), self.watch_folder, GREEN), (t("back"), self.home, SOFT))
        for path in store.config()["export_folders"]:
            self.words(path)
            self.buttons((t("stop_folder"), lambda p=path: self.stop_watch(p), AMBER))

    def stop_watch(self, path):
        def remove(c):
            return dict(export_folders=[p for p in c["export_folders"] if p != path])
        if self.saved(store.update_config, remove)[0]:
            self.say(t("home_unwatched"), 4)

    def show_panels(self):
        self.mode = "panels"
        self.draw()

    def panels_rows(self):
        self.line(t("home_panels"), GREEN, bold=True)
        self.words(t("home_beta"), AMBER)
        self.buttons(("Premiere Pro", lambda: self.install_panel("premiere"), TEXT),
                     ("DaVinci Resolve", lambda: self.install_panel("resolve"), TEXT))
        self.line(t("home_copy"), GREEN, ">", self.copy_resolve_notes)
        self.line(t("home_legacy"), SOFT, ">", lambda: self.install_panel("legacy"))
        self.buttons((t("back"), self.more_actions, SOFT))

    def copy_resolve_notes(self):
        from grin.panel_resolve import payload
        data = self.attempt(payload)
        if data:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(data)
            except TclError:
                return self.say(t("home_copy_failed"), 8)
            self.say(t("home_copied"), 6)

    def install_panel(self, kind):
        if not messagebox.askyesno(t("home_panels"), t("home_install_" + kind),
                                   parent=self.root, default="no"):
            return
        if kind == "legacy":
            if self.saved(resolve_setup.install)[0]:
                self.say(t("resolve_ok"), 20)
            return
        try:
            if kind == "premiere":
                from grin.panel_premiere import install
            else:
                from grin.panel_resolve import install
            path = install()
        except (ImportError, RuntimeError, ValueError, OSError) as exc:
            return self.say(t("home_failed", exc), 12)
        messagebox.showinfo(t("home_panels"), t("home_installed_" + kind, path), parent=self.root)
