"""Small checks shared by every module that touches paths, programs or text from outside GRIN.

Text in GRIN's JSON files can come from any local process or AI agent, so it is treated as data:
never as a path to trust, a program to run or a line to obey.
"""
import hashlib
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
import unicodedata

# Bidi overrides and isolates can make text read differently from what it is.
BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")


def network_path(value):
    """True for anything that could reach another machine: UNC, \\\\?\\ and \\\\.\\ forms, //host, with any mix of slashes."""
    if not isinstance(value, str):
        return True
    text = value.replace("/", "\\")
    if text.startswith("\\\\"):
        return True
    if sys.platform == "win32":
        drive = PureWindowsPath(value).drive
        return bool(drive) and not re.fullmatch(r"[A-Za-z]:", drive)
    return value.startswith("//")


def plain(text, limit=None):
    """One line of text without control or bidi characters. Lone surrogates are replaced."""
    text = str(text).encode("utf-8", "replace").decode("utf-8")
    text = BIDI.sub("", text)
    text = "".join(" " if unicodedata.category(c) == "Cc" else c for c in text)
    text = " ".join(text.split())
    return text[:limit] if limit else text


def no_controls(text):
    """True if text has no control characters (tabs and newlines included) and no bidi overrides."""
    return isinstance(text, str) and not BIDI.search(text) and all(
        unicodedata.category(c) not in {"Cc", "Cs", "Zl", "Zp"} for c in text
    )


def _bundled_ffmpeg():
    """Accept exactly the optional local-build binary, never a relative path or an environment override."""
    base = getattr(sys, "_MEIPASS", None)
    if not getattr(sys, "frozen", False) or not base or network_path(base) or not Path(base).is_absolute():
        return None
    path = Path(base) / "ffmpeg-win-x86_64-v9.0.2.exe"
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return None
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() == "3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec":
            return str(path)
    except OSError:
        pass
    return None


def find_program(name):
    """Resolve an absolute path, a program on PATH, or the optional frozen FFmpeg fallback.

    On Windows, CreateProcess and shutil.which look in the current folder first, so a planted ffmpeg.bat
    or ffprobe.exe there would run instead of the real one. Batch files are refused because cmd.exe
    re-parses their arguments.
    """
    path = Path(name)
    if network_path(str(path)) or not path.name:
        return None
    if path.is_absolute():
        candidates = [path]
    elif path.name == str(name):
        candidates = _on_path(path)
    else:
        return None
    for candidate in candidates:
        if sys.platform == "win32" and candidate.suffix.lower() not in {".exe", ".com"}:
            continue
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return _bundled_ffmpeg() if name == "ffmpeg" else None


def _on_path(name):
    names = [name]
    if sys.platform == "win32" and name.suffix.lower() not in {".exe", ".com"}:
        if name.suffix.lower() in {".cmd", ".bat"}:
            return
        names = [str(name) + ext for ext in (".exe", ".com")]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        folder = Path(entry.strip('"'))
        if not folder.is_absolute() or network_path(str(folder)):
            continue
        try:
            if folder.samefile(Path.cwd()):
                continue
        except OSError:
            continue
        for filename in names:
            yield folder / filename


def system_program(*parts):
    """A Windows system program by absolute path, e.g. system_program('WindowsPowerShell', 'v1.0', 'powershell.exe')."""
    root = os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows"
    if not Path(root).is_absolute() or network_path(root):
        root = r"C:\Windows"
    return str(Path(root, "System32", *parts))
