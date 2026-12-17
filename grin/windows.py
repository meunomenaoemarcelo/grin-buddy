"""Windows extras: drop files on the window, the global hotkey and notifications. Optional everywhere else."""
import base64
import ctypes as c
import os
from queue import SimpleQueue
import subprocess
import sys
import threading

from grin import safety
from grin.i18n import t

ON = sys.platform == "win32"
TOAST = r"""
[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime] > $null
$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent('ToastText02')
$n = $x.GetElementsByTagName('text')
$n.Item(0).InnerText = $env:GRIN_TITLE
$n.Item(1).InnerText = $env:GRIN_TEXT
$a = $x.CreateElement('audio'); $a.SetAttribute('silent','true'); $null = $x.DocumentElement.AppendChild($a)
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show(
  [Windows.UI.Notifications.ToastNotification]::new($x))
"""


def toast(title, text):
    """A silent notification. The text travels in variables, never inside the command."""
    if not ON:
        return
    try:
        program = safety.system_program("WindowsPowerShell", "v1.0", "powershell.exe")
        subprocess.Popen([program, "-NoProfile", "-NonInteractive", "-EncodedCommand",
                          base64.b64encode(TOAST.encode("utf-16le")).decode()],
                         env=dict(os.environ, GRIN_TITLE=safety.plain(title, 80), GRIN_TEXT=safety.plain(text, 180)),
                         creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, ValueError):
        pass


def sharp():
    """Ask Windows not to blur the window on scaled screens. Call it before creating the window."""
    if ON:
        try:
            c.windll.shcore.SetProcessDpiAwareness(1)
        except (OSError, AttributeError):
            pass


KEYS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}


def parse_hotkey(text):
    if not isinstance(text, str) or not text.isascii():
        raise ValueError(t("bad_hotkey"))
    *mods, key = text.lower().replace(" ", "").split("+")
    if not mods or len(key) != 1 or not key.isalnum() or any(m not in KEYS for m in mods):
        raise ValueError(t("bad_hotkey"))
    return sum(KEYS[m] for m in set(mods)), ord(key.upper())


def hotkey(text, queue):
    """Puts 'hotkey' in the queue when pressed, or 'hotkey_taken' once if another program already owns the keys."""
    if not ON:
        return
    try:
        mods, key = parse_hotkey(text)
    except (ValueError, TypeError):
        return

    def loop():
        from ctypes import wintypes as w
        u = c.WinDLL("user32")
        if u.RegisterHotKey(None, 1, mods | 0x4000, key):
            msg = w.MSG()
            while u.GetMessageW(c.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x312:
                    queue.put("hotkey")
        else:
            queue.put("hotkey_taken")
    threading.Thread(target=loop, daemon=True).start()


class Drop:
    """Accepts files dropped on a Tk window. The callback only copies paths to a queue."""

    def __init__(self, window):
        self.queue, self.old = SimpleQueue(), None
        if not ON:
            return
        from ctypes import wintypes as w
        kind = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        self.callback = kind(self.message)
        try:
            u, s = c.WinDLL("user32"), c.WinDLL("shell32")
            u.GetAncestor.restype, u.GetAncestor.argtypes = w.HWND, [w.HWND, w.UINT]
            self.hwnd = u.GetAncestor(window.winfo_id(), 2)
            self.swap = u.SetWindowLongPtrW
            self.swap.restype, self.swap.argtypes = c.c_void_p, [w.HWND, c.c_int, c.c_void_p]
            self.forward = u.CallWindowProcW
            self.forward.restype = c.c_ssize_t
            self.forward.argtypes = [c.c_void_p, w.HWND, w.UINT, w.WPARAM, w.LPARAM]
            self.accept = s.DragAcceptFiles
            self.accept.restype, self.accept.argtypes = None, [w.HWND, w.BOOL]
            self.query = s.DragQueryFileW
            self.query.restype, self.query.argtypes = w.UINT, [w.HANDLE, w.UINT, w.LPWSTR, w.UINT]
            self.finish = s.DragFinish
            self.finish.restype, self.finish.argtypes = None, [w.HANDLE]
            self.old = self.swap(self.hwnd, -4, c.cast(self.callback, c.c_void_p))
            if self.old:
                self.accept(self.hwnd, True)
        except (OSError, AttributeError, c.ArgumentError):
            self.old = None

    def message(self, hwnd, msg, wp, lp):
        if msg != 0x233:
            return self.forward(self.old, hwnd, msg, wp, lp)
        try:
            size = self.query(wp, 0, None, 0)
            if 0 < size <= 4096:
                text = c.create_unicode_buffer(size + 1)
                self.query(wp, 0, text, size + 1)
                self.queue.put(text.value)
        finally:
            self.finish(wp)
        return 0

    def close(self):
        if self.old:
            self.accept(self.hwnd, False)
            self.swap(self.hwnd, -4, self.old)
            self.old = None
