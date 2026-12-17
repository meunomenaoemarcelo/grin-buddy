"""Where GRIN keeps its files, and safe JSON reads and writes."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import time


def home():
    """GRIN_HOME wins. Otherwise the usual per-user data folder."""
    custom = os.environ.get("GRIN_HOME")
    if custom:
        return Path(custom)
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "GRIN"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "GRIN"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "grin"


def folder(name):
    path = home() / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def read(path, limit=1024 * 1024):
    """A JSON object, or {} when the file is missing, huge, broken or something else."""
    try:
        path = Path(path)
        if path.stat().st_size > limit:
            return {}
        data = json.loads(path.read_text("utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def write_text(path, text):
    """Write to a temporary file and swap it in, so readers never see half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        for attempt in range(8):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:  # Windows: a reader has it open for a moment
                if attempt == 7:
                    raise
                time.sleep(0.03)
    finally:
        Path(tmp).unlink(missing_ok=True)


@contextmanager
def locked(path, wait=3.0, stale=15.0):
    """Hold <path>.lock while reading and rewriting a file another process may change too.

    Without it, two writers (the frog and an agent, say) can both read the old file and the last one wins.
    A lock older than `stale` seconds is left over from a crash and is taken over.
    """
    lock = Path(str(path) + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + wait
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > stale:
                    lock.unlink(missing_ok=True)
                    continue
            except OSError:
                continue
            if time.monotonic() > end:
                raise OSError(f"{Path(path).name} is busy, try again") from None
            time.sleep(0.02)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def write(path, data):
    write_text(path, json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1))


DEFAULTS = dict(language="", export_folders=[], hotkey="win+shift+g", focus=False, setup_done=False,
                whisper_model="small", whisper_device="cpu", whisper_language="")


def config():
    saved = read(home() / "config.json")
    return {k: saved[k] if type(saved.get(k)) is type(v) else v for k, v in DEFAULTS.items()}


def configure(**changes):
    unknown = changes.keys() - DEFAULTS.keys()
    if unknown:
        raise ValueError("Unknown setting: " + ", ".join(sorted(unknown)))
    path = home() / "config.json"
    with locked(path):
        write(path, read(path) | changes)
