"""The window's normal refresh reads a Future. The worker never gets the window."""
from concurrent.futures import Future
from pathlib import Path
from threading import Thread
from tkinter import filedialog

from grin import preflight, safety
from grin.cli import _timestamp
from grin.i18n import t
from grin.ui.theme import GREEN, RED, SOFT, TEXT

PAGE = 6


def _worker(path, future):
    try:
        future.set_result((preflight.scan(path), None))
    except (OSError, ValueError) as exc:
        future.set_result(([], safety.plain(exc) or t("pf_failed")))
    except Exception:
        future.set_result(([], t("pf_failed")))


def choose(window):
    if getattr(window, "scan_job", None) and not window.scan_job.done():
        return
    formats = " ".join("*" + ext for ext in preflight.FORMATS)
    path = filedialog.askopenfilename(parent=window.root, title=t("pf_title"), filetypes=[(t("pf_video"), formats)])
    if path:
        video = Path(path)
        future = Future()
        Thread(target=_worker, args=(video, future), daemon=True).start()
        window.scan_name, window.scan_job, window.page = safety.plain(video.name), future, 0
        window.draw()


def _results(window, hits):
    count = (len(hits) + PAGE - 1) // PAGE
    window.page %= count
    start = window.page * PAGE
    window.line(t("pf_title"), GREEN, t("pf_count", len(hits)), bold=True)
    for hit in hits[start:start+PAGE]:
        window.line(f"{_timestamp(hit['start'])}  {t('pf_cli_' + hit['kind'])}", TEXT, f"{hit['duration']:.2f} s")
    if count > 1:
        window.buttons(("<", lambda: window.turn((window.page - 1) % count), TEXT),
                       (f"{window.page + 1}/{count} >", lambda: window.turn((window.page + 1) % count), TEXT))


def render(window):
    future = getattr(window, "scan_job", None)
    back = (t("back"), window.leave_mode, SOFT)
    if future is None:
        window.words(t("pf_cli_help"), TEXT)
    else:
        window.line(window.scan_name, SOFT)
        if not future.done():
            window.words(t("pf_running"))
            return window.buttons(back)
        hits, error = future.result()
        if error:
            window.words(error, RED)
        elif hits:
            _results(window, hits)
        else:
            window.words(t("pf_cli_empty"), GREEN)
    window.buttons((t("pick_video"), lambda: choose(window), GREEN), back)
