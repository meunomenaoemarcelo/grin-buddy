"""Report stable files in authorized folders separately from host events."""
import os
import stat
from pathlib import Path
import threading
import time

from grin import adapters, apps, progress, safety, store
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
    if safety.network_path(value):
        return False
    info = apps.local_info(Path(value))
    return bool(info and stat.S_ISDIR(info.st_mode))


def subscribe(key, folder=None):
    if key not in adapters.REGISTRY:
        raise ValueError(key)
    if folder is not None and not local_folder(folder):
        raise ValueError(t("bad_folder"))
    with store.locked(store.home() / "watches.json"):
        current = subscriptions()
        if folder is None:
            current.pop(key, None)
        else:
            current[key] = str(Path(folder))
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


def scan(base, extensions):
    """Regular files with a wanted extension, or None when the folder cannot be read. Links are skipped."""
    try:
        with os.scandir(base) as entries:
            paths = [Path(e.path) for e in entries if Path(e.name).suffix.lower() in extensions]
    except OSError:
        return None
    files = []
    for path in paths:
        try:
            info = path.lstat()
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            files.append((path, info))
    return files


def grin_run(args):
    """Recognize grin run, python grin.py run and python -m grin run."""
    if not args:
        return False
    program = Path(args[0]).stem.casefold()
    if program.startswith("python"):
        args = args[1:]
        while args and args[0].startswith("-"):
            flag, args = args[0], args[1:]
            if flag in ("-m", "--"):
                break
            if flag.startswith("-c") or flag == "-":
                return False
            if flag in ("-X", "-W", "--check-hash-based-pycs"):
                args = args[1:]
    return len(args) >= 2 and Path(args[0]).stem.casefold() == "grin" and args[1] == "run"


def run_parent(parent):
    """The job also identifies launchers with Python flags or inaccessible command lines."""
    job = store.read(store.home() / "progress" / f"run-{parent.pid}.json")
    if (job.get("source") == "run" and job.get("state") == "running" and job.get("pid") == parent.pid
            and store.finite(job.get("started")) and job["started"] >= parent.create_time()):
        return True
    try:
        return grin_run(parent.cmdline())
    except (psutil.Error, OSError):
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
            files = scan(base, extensions)
            if files is None:
                continue
            ready[base] = extensions
            for path, info in files:
                seen.add(path)
                self.track(path, info, now, base, profiles, conversions)
        self.filters = ready
        self.forget(seen, ready)

    def track(self, path, info, now, base, profiles, conversions):
        """One file in a watched folder: start, update or finish its job."""
        signature = info.st_size, info.st_mtime_ns
        old = self.files.get(path)
        if conversions and "handbrake-" + progress.output_key(path) in conversions:
            self.files[path] = [signature, now, None]   # HandBrakeCLI already reports this one
            return
        if old is None:
            # A new one-shot image may already be complete at the first poll.
            known = path.suffix.lower() in self.filters.get(base, ())
            # Legacy /watch still requires growth.
            if not known or not info.st_size or path.suffix.lower() not in profiles.get(base, ()):
                self.files[path] = [signature, now, None]
                return
        if old is None or signature != old[0]:
            job = (old and old[2]) or "export-" + progress.output_key(path)
            self.files[path] = [signature, now, job]
            progress.mark(job, path.name, step=f"{info.st_size / 1e6:.1f} MB", source="folder")
        elif old[2] and now - old[1] >= QUIET and finished(path):
            progress.mark(old[2], path.name, step=t("stable"), state="ok", source="folder")
            old[2] = None

    def forget(self, seen, ready):
        """Files that left a watched folder."""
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
                if any(run_parent(parent) for parent in p.parents()[:3]):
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
