"""Notices renders nobody reported: ffmpeg processes and video files growing in your export folders.

A growing file only says "exporting" and "done". There is no percentage, so GRIN does not invent one.
"""
import hashlib
import os
from pathlib import Path
import threading
import time

from grin import progress, store

VIDEO = {".mp4", ".mov", ".mxf", ".mkv", ".avi", ".m4v", ".webm", ".mpg"}
QUIET = 20            # seconds without growing before a file counts as finished
try:
    import psutil
except ImportError:   # optional: without it, only the folders are watched
    psutil = None


def finished(path):
    """True when the writer let go of the file (Windows) and it is not empty."""
    try:
        with open(path, "r+b"):
            return os.path.getsize(path) > 0
    except OSError:
        return False


class Watcher:
    def __init__(self):
        self.files = {}       # path -> [size, time of last growth, job id or None]
        self.processes = {}   # pid -> job id

    def folders(self, now):
        seen = set()
        folders = store.config()["export_folders"]
        conversions = {j["id"] for j in progress.items(now) if j["source"] == "handbrake"} if folders else set()
        for base in folders:
            try:
                entries = [e for e in os.scandir(base) if Path(e.name).suffix.lower() in VIDEO and e.is_file()]
            except OSError:
                continue
            for e in entries:
                seen.add(e.path)
                try:
                    size = os.stat(e.path).st_size
                except OSError:
                    continue
                if conversions and "handbrake-" + progress.output_key(e.path) in conversions:
                    self.files[e.path] = [size, now, None]
                    continue
                old = self.files.get(e.path)
                if old is None:
                    # Files already there when GRIN opens are not new exports.
                    self.files[e.path] = [size, now, None]
                elif size > old[0]:
                    old[:2] = [size, now]
                    old[2] = old[2] or "export-" + hashlib.sha1(e.path.encode()).hexdigest()[:12]
                    progress.mark(old[2], e.name, step=f"{size / 1e6:.0f} MB", source="folder")
                elif old[2] and now - old[1] >= QUIET and finished(e.path):
                    progress.mark(old[2], e.name, 100, f"{size / 1e6:.0f} MB", "ok", source="folder")
                    old[2] = None
        for path in self.files.keys() - seen:
            job = self.files.pop(path)[2]
            if job:
                progress.mark(job, Path(path).name, step="the file was removed", state="error", source="folder")

    def ffmpeg(self):
        if not psutil:
            return
        alive = {}
        for p in psutil.process_iter(["name"]):
            if (p.info["name"] or "").lower() not in ("ffmpeg", "ffmpeg.exe"):
                continue
            try:
                parents = " ".join(" ".join(x.cmdline()) for x in p.parents()[:3])
                if "grin" in parents and " run " in parents:
                    continue   # grin run already reports it
                args = p.cmdline()
            except (psutil.Error, OSError):
                args = []
            name = Path(args[-1]).name if len(args) > 1 and not args[-1].startswith("-") else "ffmpeg"
            alive[p.pid] = name
        for pid, name in alive.items():
            self.processes[pid] = name
            progress.mark(f"ffmpeg-{pid}", name, source="ffmpeg")
        for pid in self.processes.keys() - alive.keys():
            # The exit code of someone else's process is unknown: say it ended, not that it worked.
            progress.mark(f"ffmpeg-{pid}", self.processes.pop(pid), step="ffmpeg closed, check the file",
                          state="ok", source="ffmpeg")

    def tick(self, now=None):
        self.folders(now or time.time())
        self.ffmpeg()

    def start(self, stop):
        def loop():
            while not stop.wait(3):
                try:
                    self.tick()
                except Exception:   # a watcher problem must never close the window
                    continue
        threading.Thread(target=loop, daemon=True).start()
