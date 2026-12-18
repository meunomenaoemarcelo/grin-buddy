"""Small checks shared by every module that touches paths, programs or text from outside GRIN.

Text in GRIN's JSON files can come from any local process or AI agent, so it is treated as data:
never as a path to trust, a program to run or a line to obey.
"""
import os
from pathlib import Path, PureWindowsPath
import re
import sys
import unicodedata

# Bidi overrides and isolates can make text read differently from what it is.
BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")


def network_path(value):
    """Reject non-strings, literal // prefixes and Windows UNC or device syntax on Windows.

    This syntax check cannot detect mapped drives, remote mounts or links to remote storage.
    """
    if not isinstance(value, str):
        return True
    if sys.platform != "win32":
        return value.startswith("//")
    if value.replace("/", "\\").startswith("\\\\"):
        return True
    drive = PureWindowsPath(value).drive
    return bool(drive) and not re.fullmatch(r"[A-Za-z]:", drive)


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


def find_program(name):
    """Return an absolute executable path or None. Only bare names search PATH, skipping
    the current folder. Explicit paths may point there. Network syntax is rejected,
    but links, mounts and mapped drives may still lead to remote storage.

    On Windows, CreateProcess and shutil.which look in the current folder first, so a planted ffmpeg.bat
    or ffprobe.exe there would run instead of the real one. Batch files are refused because cmd.exe
    re-parses their arguments.
    """
    path = Path(name)
    if network_path(str(name)) or not path.name:
        return None
    if path.name == str(name):
        candidates = _on_path(path)
    else:
        path = path.absolute()
        if network_path(str(path)):
            return None
        candidates = _program_names(path)
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def _program_names(path):
    if sys.platform != "win32" or path.suffix.lower() in {".exe", ".com"}:
        return [path]
    if path.suffix.lower() in {".cmd", ".bat"}:
        return []
    return [Path(str(path) + ext) for ext in (".exe", ".com")]


def _on_path(name):
    names = _program_names(name)
    for entry in os.get_exec_path():
        if sys.platform == "win32":
            entry = entry.strip('"')
        folder = Path(entry)
        if not folder.is_absolute() or network_path(entry):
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
