"""Where GRIN keeps its files, and safe JSON reads and writes."""
from contextlib import contextmanager
import errno
import json
import math
import os
from pathlib import Path
import stat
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


def finite(value):
    """JSON number representable as a finite float, including large integers."""
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _read_object(path, limit=1024 * 1024):
    """Bound the read on the same descriptor that passed the regular-file check."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    if not stat.S_ISREG(os.lstat(path).st_mode):
        raise ValueError
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError
    return data


def read(path, limit=1024 * 1024):
    """A JSON object, or {} when the file is missing, huge, broken or something else."""
    try:
        return _read_object(path, limit)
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


# What the OS says when someone else holds the lock: msvcrt gives EACCES or EDEADLOCK, flock gives EAGAIN.
CONTENDED = {errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, getattr(errno, "EDEADLOCK", errno.EDEADLK), errno.EDEADLK}


class Busy(OSError):
    """Another GRIN process held the file for too long."""


def _try_lock(fd):
    """Ask the operating system for the lock. It is released by itself if the process dies."""
    if sys.platform == "win32":
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(fd):
    if sys.platform == "win32":
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)


@contextmanager
def locked(path, wait=3.0):
    """Hold the lock of <path> while reading and rewriting a file another process may change too.

    Without it, two writers (the frog and an agent, say) can both read the old file and the last one wins.
    The lock belongs to the operating system: if a process crashes, it is released. The <path>.lock file
    itself stays on disk and is harmless. Not reentrant: do not call locked() again for the same path inside.
    Raises Busy after `wait` seconds.
    """
    lock = Path(str(path) + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock, os.O_RDWR | os.O_CREAT)
    try:
        end = time.monotonic() + wait
        while True:
            try:
                _try_lock(fd)
                break
            except OSError as e:
                if e.errno not in CONTENDED:
                    raise
                if time.monotonic() > end:
                    raise Busy(Path(path).name) from None
                time.sleep(0.02)
        try:
            yield
        finally:
            _unlock(fd)
    finally:
        os.close(fd)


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
    update_config(lambda current: changes)


def update_config(change):
    """change(current settings) returns the settings to save. Runs inside the lock, so nothing is lost."""
    path = home() / "config.json"
    with locked(path):
        try:
            saved = _read_object(path)
        except FileNotFoundError:
            saved = {}
        except (OSError, ValueError, RecursionError) as exc:
            from grin.i18n import t
            raise ValueError(t("config_read_failed")) from exc
        changes = change({k: saved[k] if type(saved.get(k)) is type(v) else v for k, v in DEFAULTS.items()})
        unknown = changes.keys() - DEFAULTS.keys()
        if unknown:
            raise ValueError("Unknown setting: " + ", ".join(sorted(unknown)))
        write(path, saved | changes)
