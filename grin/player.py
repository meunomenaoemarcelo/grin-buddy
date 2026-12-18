"""Built-in review player: the local review page in its own window (Windows, WebView2 through pywebview).

The window runs in a child process, so a WebView2 problem never takes the frog down. The child shows only
the loopback page that review.serve started. It gets no Python API, no devtools and no other address.
When anything is missing, GRIN opens the same page in the default browser, as before.

Parent, on the Tk main thread:   player.open_review(root, server.url)
Child, from source:              python -m grin.player http://127.0.0.1:PORT/#KEY
Child, frozen:                   grin.exe --internal-player http://127.0.0.1:PORT/#KEY   (calls main(argv[2:]))
"""
from importlib.util import find_spec
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser

FLAG = "--internal-player"           # the frozen executable's switch for the child
UNAVAILABLE = 3                      # the child could not show a window: the parent opens the browser
BAD_URL = 2
POLL_MS = 400
GRACE = 20.0                         # seconds for the WebView to load the review origin
WEBVIEW2 = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"   # Evergreen WebView2 runtime, per Microsoft's docs
BACKGROUND = "#0c1110"               # --bg in web/style.css, so the window never shows a white frame
HIDDEN = dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
KEY = re.compile(r"[A-Za-z0-9_-]{16,128}")

_current = None                      # the one player window GRIN owns: Player or None


def check_url(url):
    """The review page or ValueError. Only http://127.0.0.1:PORT/ with the key after #."""
    if not isinstance(url, str) or len(url) > 300 or any(c.isspace() or ord(c) < 32 for c in url):
        raise ValueError("Not a review address")
    parts = urllib.parse.urlsplit(url)
    try:
        port = parts.port
    except ValueError:
        port = None
    if (parts.scheme != "http" or parts.hostname != "127.0.0.1" or parts.netloc != f"127.0.0.1:{port}"
            or not port or parts.path not in ("", "/") or parts.query or not KEY.fullmatch(parts.fragment)):
        raise ValueError("Not a review address")
    return f"http://127.0.0.1:{port}/#{parts.fragment}"


def same_origin(url, page):
    """True when url points to the same local server as page (any path)."""
    try:
        a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(page)
        return a.scheme == "http" and a.hostname == "127.0.0.1" and a.port == b.port and a.netloc == b.netloc
    except (ValueError, TypeError, AttributeError):
        return False


def runtime_version():
    """Installed WebView2 runtime version, or ""."""
    if sys.platform != "win32":
        return ""
    try:
        import winreg
    except ImportError:
        return ""
    places = ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\\" + WEBVIEW2),
              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\EdgeUpdate\Clients\\" + WEBVIEW2),
              (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\EdgeUpdate\Clients\\" + WEBVIEW2))
    for hive, path in places:
        try:
            with winreg.OpenKey(hive, path) as key:
                value = str(winreg.QueryValueEx(key, "pv")[0]).strip()
        except (OSError, ValueError):
            continue
        if value and value != "0.0.0.0":
            return value
    return ""


def has_webview():
    try:
        return find_spec("webview") is not None
    except (ImportError, ValueError):
        return False


def available():
    """The built-in player can start here. GRIN_PLAYER=browser always uses the browser."""
    try:
        return (os.environ.get("GRIN_PLAYER", "").strip().lower() != "browser" and sys.platform == "win32"
                and bool(sys.executable) and has_webview() and bool(runtime_version()))
    except Exception:    # never let a check stop the review from opening
        logging.exception("player check")
        return False


def command(url):
    if getattr(sys, "frozen", False):
        return [sys.executable, FLAG, url]
    return [sys.executable, "-m", "grin.player", url]


def spawn(url):
    cwd = None if getattr(sys, "frozen", False) else str(Path(__file__).resolve().parent.parent)
    return subprocess.Popen(command(url), cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, close_fds=True, **HIDDEN)


def browser(url):
    try:
        webbrowser.open(url)
    except Exception:    # no browser registered: the page address is still shown in the window
        logging.exception("browser")
    return "browser"


class Player:
    def __init__(self, process, url):
        self.process, self.url, self.started, self.fell_back = process, url, time.monotonic(), False

    def alive(self):
        try:
            return self.process.poll() is None
        except OSError:
            return False

    def close(self):
        if self.alive():
            try:
                self.process.terminate()
            except OSError:
                pass


def focus(pid):
    """Bring the player window to the front. GRIN is in front when this runs, so Windows allows it."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32, found = ctypes.windll.user32, []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def each(hwnd, _):
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and user32.IsWindowVisible(hwnd):
                found.append(hwnd)
                return False
            return True

        user32.EnumWindows(each, 0)
        for hwnd in found[:1]:
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)    # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
        return bool(found)
    except Exception:
        return False


def watch(root, player):
    """Poll the child from the Tk loop. A child that could not start sends the page to the browser once."""
    def check():
        if player is not _current or player.fell_back:
            return
        try:
            code = player.process.poll()
        except OSError:
            code = UNAVAILABLE
        if code is None:
            return schedule()
        if code == UNAVAILABLE:    # including a hung WebView that never loaded the review
            player.fell_back = True
            browser(player.url)

    def schedule():
        slow = time.monotonic() - player.started > GRACE
        try:
            root.after(POLL_MS * 5 if slow else POLL_MS, check)
        except Exception:    # the GRIN window is gone
            pass

    schedule()


def open_review(root, url):
    """Show the review page. Call from the Tk main thread; never blocks, never raises.

    Returns "player" (built-in window), "browser" (default browser) or "" (address refused)."""
    global _current
    try:
        url = check_url(url)
    except ValueError:
        return ""
    try:
        if not available():
            return browser(url)
        if _current is not None and _current.alive():
            if _current.url == url:
                focus(_current.process.pid)
                return "player"
            _current.close()    # the old review's server is closing anyway
        try:
            process = spawn(url)
        except (OSError, ValueError, subprocess.SubprocessError):
            logging.exception("player start")
            _current = None
            return browser(url)
        _current = Player(process, url)
        watch(root, _current)
        return "player"
    except Exception:
        logging.exception("player")
        return browser(url)


def close():
    """Close the player window, if GRIN opened one."""
    global _current
    if _current is not None:
        _current.close()
    _current = None


# ---------------------------------------------------------------- child process

def title():
    try:
        from grin import i18n
        return i18n.t("player_title")
    except Exception:
        return "GRIN"


def follow_parent(parent, window):
    """Close the window when GRIN quits, so no orphan player stays on screen."""
    def wait():
        try:
            import psutil
            psutil.Process(parent).wait()
        except Exception:
            return    # cannot tell: the window still closes with its own button
        try:
            window.destroy()
        except Exception:
            pass
        time.sleep(3)
        os._exit(0)
    if parent:
        threading.Thread(target=wait, daemon=True).start()


def settings(webview):
    """No devtools, no downloads, no remote debugging, whatever the pywebview version calls them."""
    s = getattr(webview, "settings", None)
    # pywebview 6 uses its own mapping type with a fixed set of writable keys.
    if s is None or not hasattr(s, "__setitem__"):
        return
    for name, value in (("ALLOW_DOWNLOADS", False), ("ALLOW_FILE_URLS", False), ("OPEN_DEVTOOLS_IN_DEBUG", False),
                        ("REMOTE_DEBUGGING_PORT", None)):
        if name in s:
            s[name] = value


def supported(function, **options):
    """Only the options this pywebview version knows, so an older one still opens the window."""
    import inspect
    try:
        known = inspect.signature(function).parameters
    except (TypeError, ValueError):
        return options
    if any(p.kind is p.VAR_KEYWORD for p in known.values()):
        return options
    return {k: v for k, v in options.items() if k in known}


def guard(window, url, startup):
    """If the page ever leaves the local server, close the window instead of showing it."""
    def loaded(*_):
        try:
            current = window.get_current_url()
        except Exception:
            return
        # about:blank and data: show up around the first navigation: only a real other site closes the window.
        scheme = urllib.parse.urlsplit(current or "").scheme.lower() if isinstance(current, str) else ""
        if same_origin(current, url):
            startup.cancel()
        elif scheme in ("http", "https", "file"):
            logging.error("player left the review page")
            try:
                window.destroy()
            except Exception:
                os._exit(1)
    return loaded


def main(argv=None):
    """Child entry point. Exit codes: 0 closed, 1 crashed after showing, 2 bad address, 3 could not show."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == [FLAG]:
        argv = argv[1:]
    try:
        url = check_url(argv[0] if argv else "")
    except ValueError:
        return BAD_URL
    try:
        import webview
    except Exception:
        return UNAVAILABLE
    shown = threading.Event()
    # A failed WebView initialization can leave a blank native window and a
    # running WinForms event loop. Only this disposable child may exit here.
    startup = threading.Timer(GRACE, os._exit, args=(UNAVAILABLE,))
    startup.daemon = True
    try:
        startup.start()
        settings(webview)
        window = webview.create_window(title(), url=url, **supported(
            webview.create_window, width=1280, height=820, min_size=(720, 480), background_color=BACKGROUND,
            text_select=True))
        window.events.shown += lambda *_: shown.set()
        window.events.loaded += guard(window, url, startup)
        follow_parent(os.getppid(), window)
        # edgechromium only: an older engine cannot run the page or open the microphone.
        webview.start(gui="edgechromium", debug=False, **supported(webview.start, private_mode=True))
    except Exception:
        logging.exception("player")
        return 1 if shown.is_set() else UNAVAILABLE
    finally:
        startup.cancel()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
