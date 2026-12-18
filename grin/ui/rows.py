"""What is on screen: each tab as rows of (kind, data). Building rows never draws."""
from pathlib import Path
import shutil
import textwrap
import time
from tkinter import filedialog

from grin import adapters, apps, cartridge, progress, review, store, watch, windows
from grin.i18n import t
from grin.ui.theme import BG, TEXT, SOFT, LINE, FIELD, ACTIVE, HOVER, GREEN, AMBER, RED, COLS, TABS, PAGE, COMMANDS, LOW_DISK  # noqa: F401


class Rows:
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
        if not typed.startswith("/") and self.message and time.monotonic() < self.until:
            self.words(self.message, GREEN)
        if typed.startswith("/"):
            for name in COMMANDS:
                if name.startswith(typed[1:].split(" ")[0]):
                    self.line("/" + name, GREEN, t("c_" + name), lambda n=name: self.command(n))
            return
        if self.mode in ("apps", "select_apps", "profiles", "profile"):
            return self.app_rows()
        if self.mode in ("history", "export", "panels", "watches", "help", "tools"):
            return getattr(self, self.mode + "_rows")()
        if self.mode == "preflight":
            from grin.ui.preflight import render
            return render(self)
        if self.mode in ("setup", "home"):
            return self.home_rows()
        if self.mode == "eject":
            self.line(t("where"), TEXT, bold=True)
            self.words(t("where_hint"))
            return self.buttons((t("home_save_eject"), self.submit, GREEN),
                                (t("eject_anyway"), self.eject, TEXT), (t("cancel"), self.escape, SOFT))
        self.question_rows()
        getattr(self, "tab_" + (self.tab or "rest"))()

    def question_rows(self):
        if self.questions and self.tab in (None, "now"):
            q = self.questions[0]
            more = t("more", len(self.questions) - 1) if len(self.questions) > 1 else ""
            self.line(t("sent_by", q.get("source", "agent")), AMBER, more)
            self.words(q["question"], TEXT, True)
            self.words(q.get("detail", ""))
            self.buttons(*((o, lambda o=o: self.answer(q["id"], o), GREEN if i == 0 else TEXT)
                           for i, o in enumerate(q["options"])))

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
        self.buttons((t("profiles"), self.profiles, GREEN), (t("home_panels"), self.show_panels, TEXT))
        if self.mode == "apps":
            for key in adapters.NAMES:
                if key in enabled:
                    self.line(t("app_" + key), GREEN, t("disable"), lambda k=key: self.disable_app(k))
            self.words(t("app_scope"))
            self.buttons((t("lookup"), self.find_apps, GREEN),
                         (t("manual_apps"), lambda: self.find_apps(True), TEXT))
        else:
            self.offer_rows(enabled)
        self.buttons((t("skip"), self.leave_apps, SOFT))

    def offer_rows(self, enabled):
        """After a search: what was found, with a box to tick for each app GRIN can connect to."""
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
        if not self.questions:
            self.home_rows()

    def tab_now(self):
        for j in self.jobs[:6]:
            self.job(j)
            if j["state"] == "error" and j["step"]:
                self.words(j["step"][:120])
        ended = [j["id"] for j in self.jobs if j["state"] != "running" or j["stale"]]
        low = []
        folders = [str(store.home()), *store.config()["export_folders"]]
        for base in {Path(p).anchor for p in folders if watch.local_folder(p)}:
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
        self.buttons((t("home_watch"), self.show_watches, GREEN))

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
            self.buttons((t("stopped"), lambda: self.project_note("stopped"), TEXT),
                         (t("next"), lambda: self.project_note("next"), TEXT),
                         (t("decided"), lambda: self.project_note("decision"), TEXT))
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
        options = [(t("home_review"), self.choose_video, RED), (t("pf_title"), self.show_preflight, TEXT)]
        if self.server:
            self.line(t("review_open"), GREEN, self.server.review.video.name[:18])
            options.append((t("open_review"), self.reopen_review, TEXT))
            options.append((t("home_browser"), self.browser_review, TEXT))
            self.words(t("home_browser_hint"))
        last = review.latest()
        if last:
            self.line(t("last_review"), SOFT, t("notes", len(last.get("notes", []))))
            options.append((t("open_notes"), lambda: self.attempt(cartridge.open_path, last["folder"]), TEXT))
            options.append((t("history_title"), self.show_history, TEXT))
            options.append((t("export_title"), self.show_export, TEXT))
        if not review.has_whisper():
            self.words(t("home_typed"), AMBER)
        self.buttons(*options)
