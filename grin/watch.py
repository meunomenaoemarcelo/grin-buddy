"""Report stable files in authorized folders separately from host events."""
import os
import stat
from pathlib import Path
import threading
import time

from grin import adapters, apps, progress, store
from grin.i18n import t

VIDEO = {".mp4", ".mov", ".mxf", ".mkv", ".avi", ".m4v", ".webm", ".mpg"}
AUDIO = set(".wav .aif .aiff .flac .mp3 .m4a .aac .ogg .opus .caf .bwf .w64 .alac".split())
PHOTO = set(".jpg .jpeg .png .tif .tiff .webp .avif .heic .jxl .dng".split())
IMAGE = PHOTO | {".psd", ".psb", ".gif", ".bmp", ".pdf"}
MOTION = VIDEO | IMAGE | {".exr", ".dpx", ".tga", ".hdr", ".cin"}
FILTERS = {
    "video": VIDEO | {".m2ts", ".ts", ".mpeg", ".flv"},
    "audio": AUDIO,
    "photo": PHOTO,
    "image": IMAGE,
    "design": IMAGE | {".svg", ".eps"},
    "motion": MOTION,
    "encode": MOTION | AUDIO | {".m2v", ".mpeg", ".m2ts"},
}


def subscriptions():
    data = store.read(store.home() / "watches.json")
    if type(data.get("schema")) is not int or data["schema"] != 1:
        return {}
    return {k: data[k] for k in adapters.REGISTRY if isinstance(data.get(k), str)}


def local_folder(value):
    if not isinstance(value, str) or value.startswith(("//", "\\\\")):
        return False
    info = apps.local_info(Path(value))
    return bool(info and stat.S_ISDIR(info.st_mode))


def subscribe(key, folder=None):
    if key not in adapters.REGISTRY:
        raise ValueError(key)
    current = subscriptions()
    if folder is None:
        current.pop(key, None)
    elif local_folder(folder):
        current[key] = str(Path(folder))
    else:
        raise ValueError(t("bad_folder"))
    store.write(store.home() / "watches.json", {"schema": 1, **current})


def targets(subscribed):
    result, profiles = {}, {}
    for base in store.config()["export_folders"]:
        if local_folder(base):
            result[Path(base)] = set(VIDEO)
    for key, base in subscribed.items():
        if local_folder(base):
            profiles.setdefault(Path(base), set()).update(FILTERS[adapters.REGISTRY[key].media])
    for base, extensions in profiles.items():
        result.setdefault(base, set()).update(extensions)
    return result, profiles


QUIET = 20            # seconds without size or modification changes
try:
    import psutil
except ImportError:   # optional: without it, only the folders are watched
    psutil = None


def finished(path):
    """A readability check cannot prove the writer finished."""
    try:
        with open(path, "rb"):
            return os.path.getsize(path) > 0
    except OSError:
        return False


class Watcher:
    def __init__(self):
        self.files = {}       # path -> [(size, mtime), last change, job id or None]
        self.filters = {}
        self.processes = {}   # pid -> job id

    def folders(self, now):
        seen = set()
        folders, profiles = targets(subscriptions())
        conversions = {j["id"] for j in progress.items(now) if j["source"] == "handbrake"} if folders else set()
        ready = {}
        for base, extensions in folders.items():
            try:
                with os.scandir(base) as entries:
                    paths = [Path(e.path) for e in entries if Path(e.name).suffix.lower() in extensions]
            except OSError:
                continue
            ready[base] = extensions
            for path in paths:
                try:
                    info = path.lstat()
                except OSError:
                    continue
                if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    continue
                seen.add(path)
                signature = info.st_size, info.st_mtime_ns
                old = self.files.get(path)
                if conversions and "handbrake-" + progress.output_key(path) in conversions:
                    self.files[path] = [signature, now, None]
                    continue
                if old is None:
                    # A new one-shot image may already be complete at the first poll.
                    known = path.suffix.lower() in self.filters.get(base, ())
                    # Legacy /watch still requires growth.
                    if not known or not info.st_size or path.suffix.lower() not in profiles.get(base, ()):
                        self.files[path] = [signature, now, None]
                        continue
                if old is None or signature != old[0]:
                    job = (old and old[2]) or "export-" + progress.output_key(path)
                    self.files[path] = [signature, now, job]
                    progress.mark(job, path.name, step=f"{info.st_size / 1e6:.1f} MB", source="folder")
                elif old[2] and now - old[1] >= QUIET and finished(path):
                    progress.mark(old[2], path.name, step=t("stable"), state="ok", source="folder")
                    old[2] = None
        self.filters = ready
        for path in self.files.keys() - seen:
            job = self.files.pop(path)[2]
            if job:
                if path.suffix.lower() in ready.get(path.parent, ()):
                    progress.mark(job, path.name, step=t("removed"), state="error", source="folder")
                else:
                    progress.dismiss(job)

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
