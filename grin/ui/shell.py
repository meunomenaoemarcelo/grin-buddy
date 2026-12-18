"""Per-user appearance and Windows foreground-editor detection."""
import tkinter as tk

from grin import store, windows
from grin.i18n import t
from grin.ui.theme import ACTIVE, BG, FIELD, GREEN, SOFT, TEXT

DEFAULT = dict(size=11, top=True, still=False, auto=False, expanded=False, width=0, height=0)
EDITORS = {"adobe premiere pro.exe", "resolve.exe", "afterfx.exe", "avidmediacomposer.exe", "vegas.exe",
           "capcut.exe", "blender.exe", "kdenlive.exe"}


def appearance():
    saved = store.read(store.home() / "visual.json")
    values = {k: saved[k] if type(saved.get(k)) is type(v) else v for k, v in DEFAULT.items()}
    if values["size"] not in (10, 11, 12, 14):
        values["size"] = DEFAULT["size"]
    return values


def editor_active():
    if not windows.ON:
        return False
    import ctypes
    from ctypes import wintypes
    import psutil
    api = ctypes.windll.user32
    api.GetForegroundWindow.restype = wintypes.HWND
    pid = wintypes.DWORD()
    api.GetWindowThreadProcessId(wintypes.HWND(api.GetForegroundWindow()), ctypes.byref(pid))
    try:
        return bool(pid.value and psutil.Process(pid.value).name().lower() in EDITORS)
    except (OSError, psutil.Error):
        return False


class Shell:
    def setup_shell(self):
        self.visual = appearance()
        self.expanded = self.visual["expanded"]
        self.automatic = self.override = False
        self.offset = self.limit = 0
        self.key_focus = self.location = self.tooltip = self.tip_timer = None
        self.resizing = False
        self.apply_visual()
        for target in (self.entry, self.c):
            target.bind("<Tab>", lambda e: self.step(1))
            target.bind("<Shift-Tab>", lambda e: self.step(-1))
            target.bind("<Prior>", lambda e: self.scroll(-self.visible))
            target.bind("<Next>", lambda e: self.scroll(self.visible))
            target.bind("<MouseWheel>", lambda e: self.scroll(-3 if e.delta > 0 else 3))
            target.bind("<Button-4>", lambda e: self.scroll(-3))
            target.bind("<Button-5>", lambda e: self.scroll(3))
        self.c.bind("<Return>", self.activate)
        self.c.bind("<space>", self.activate)
        self.c.bind("<Down>", lambda e: self.step(1))
        self.c.bind("<Up>", lambda e: self.step(-1))
        self.c.bind("<Escape>", lambda e: self.entry.focus_set())
        self.c.bind("<Leave>", self.leave)
        self.entry.bind("<FocusIn>", self.unselect)

    def apply_visual(self):
        self.root.attributes("-topmost", self.visual["top"])
        for f in self.fonts.values():
            f.configure(size=self.visual["size"])
        self.dx = self.fonts["n"].measure("0")
        self.dy = self.fonts["n"].metrics("linespace")
        self.row = round(1.95 * self.dy)

    def save_visual(self):
        if self.live:
            try:
                store.write(store.home() / "visual.json", self.visual)
            except OSError:
                self.say(t("shell_save_error"))

    def expand(self):
        self.change_size(True)

    def compact(self):
        self.change_size(False)

    def change_size(self, expand):
        self.small = self.automatic = False
        self.expanded = self.visual["expanded"] = expand
        self.save_visual()
        self.draw()

    def auto_mini(self):
        if not self.visual["auto"] or not self.live:
            return
        if editor_active():
            if not self.small and not self.override and not self.mode and not self.value.get():
                self.small = self.automatic = True
        else:
            self.override = False
            if self.automatic:
                self.small = self.automatic = False

    def preferences(self):
        if getattr(self, "prefs", None) and self.prefs.winfo_exists():
            self.prefs.lift()
            return
        dialog = self.prefs = tk.Toplevel(self.root, bg=BG, padx=18, pady=15)
        dialog.title("GRIN  /  " + t("shell_preferences"))
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        text = dict(bg=BG, fg=TEXT, font=self.fonts["n"])
        options = dict(**text, activebackground=ACTIVE, activeforeground=GREEN, selectcolor=FIELD)
        tk.Label(dialog, text=t("shell_size"), **text).pack(anchor="w")
        sizes = tk.Frame(dialog, bg=BG)
        sizes.pack(anchor="w", pady=(4, 10))
        size = tk.IntVar(dialog, self.visual["size"])
        for n in (10, 11, 12, 14):
            tk.Radiobutton(sizes, text=str(n), variable=size, value=n, **options).pack(side="left")
        variables = {}
        for key in ("top", "still", "auto"):
            if key == "auto" and not windows.ON:
                continue
            variables[key] = tk.BooleanVar(dialog, self.visual[key])
            tk.Checkbutton(dialog, text=t("shell_" + key), variable=variables[key], **options).pack(anchor="w")
        tk.Label(dialog, text=t("shell_keys"), bg=BG, fg=SOFT, font=self.fonts["n"]).pack(pady=12)

        def apply():
            self.visual.update({key: var.get() for key, var in variables.items()}, size=size.get())
            dialog.destroy()
            self.apply_visual()
            self.save_visual()
            self.draw()

        tk.Button(dialog, text=t("shell_apply"), bg=GREEN, fg=BG, font=self.fonts["b"], command=apply,
                  padx=12, pady=4, relief="flat").pack(side="right")
        dialog.bind("<Return>", lambda e: apply())
        dialog.focus_set()
