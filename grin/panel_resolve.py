"""Install the GRIN review window into DaVinci Resolve, only on explicit request.

The window is one Lua Utility script. Resolve Free may refuse io.open, so the script
never reads files: it opens with the notes of the latest review embedded at install
time, and accepts newer notes pasted as text. It parses that text as data only.
"""
import os
from pathlib import Path
import stat
import sys

from grin import cartridge, i18n, safety, store
from grin.resolve_native import _quote

SOURCE = Path(__file__).resolve().parent / "panels" / "resolve" / "review.lua"
NAME = "GRIN Review.lua"
HEADER = "GRIN-RESOLVE 1"
LIMIT = 5000
# Sentences used inside the Lua window. Each key is "drp_" + the name the script uses.
LABELS = ("title", "hint", "load", "review", "pasted", "target", "col_tc", "col_state", "col_note",
          "new", "same", "busy", "preview", "empty", "too_long", "open", "changed", "stale", "pick",
          "unavailable", "jump", "add", "ask", "confirm", "cancel", "cancelled", "result", "close",
          "no_window")


def target():
    """Resolve's per-user Fusion folder. Its Scripts/Utility entries appear under Workspace > Scripts."""
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if not appdata:
            raise ValueError(i18n.t("drp_path"))
        return Path(appdata) / "Blackmagic Design/DaVinci Resolve/Support/Fusion"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion"
    return Path.home() / ".local/share/DaVinciResolve/Fusion"


def _note(note):
    if not isinstance(note, dict):
        raise ValueError(i18n.t("drp_invalid"))
    seconds, text = note.get("t"), note.get("text")
    if not store.finite(seconds) or not 0 <= seconds <= 1e6:
        raise ValueError(i18n.t("drp_invalid"))
    if not isinstance(text, str) or len(text) > 1000 or not safety.plain(text):
        raise ValueError(i18n.t("drp_invalid"))
    return float(seconds), safety.plain(text)


def payload(last=None) -> str:
    """Text for the window's paste box: a header, then one "seconds<TAB>hex UTF-8" line per note.

    Hex keeps tabs, quotes and anything that looks like code out of the pasted text."""
    if last is None:
        from grin import review
        last = review.latest()
    if not isinstance(last, dict):
        raise ValueError(i18n.t("drp_no_review"))
    notes = last.get("notes")
    if not isinstance(notes, list) or not 1 <= len(notes) <= LIMIT:
        raise ValueError(i18n.t("drp_invalid"))
    rows = sorted((_note(n) for n in notes), key=lambda row: row[0])
    fps = last.get("fps")
    fps = f"{fps:g}" if store.finite(fps) and 1 <= fps <= 240 else ""
    name = safety.plain(last.get("video_name") or "", 200) if isinstance(last.get("video_name"), str) else ""
    made = safety.plain(last.get("created") or "", 40) if isinstance(last.get("created"), str) else ""
    lines = [f"{HEADER}\t{fps}\t{name.encode().hex()}\t{made.encode().hex()}"]
    lines += [f"{seconds:.4f}\t{text.encode().hex()}" for seconds, text in rows]
    return "\n".join(lines) + "\n"


def script(initial=""):
    """The complete Lua source in the current language, ASCII only."""
    labels = "\n".join(f"  {k} = {_quote(i18n.t('drp_' + k))}," for k in LABELS)
    source = SOURCE.read_text("ascii")
    text = source.replace("@labels@", labels).replace("@payload@", _quote(initial))
    text.encode("ascii")
    return text


def _directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(i18n.t("drp_path"))


def _prepare(base):
    """Fusion must already exist. Create only Scripts and Utility inside it, never through a link."""
    if ".." in base.parts or not base.is_absolute():
        raise ValueError(i18n.t("drp_path"))
    try:
        for path in (*reversed(base.parents), base):
            _directory(path)
    except FileNotFoundError:
        raise ValueError(i18n.t("drp_missing")) from None
    folder = base
    for name in ("Scripts", "Utility"):
        folder = folder / name
        try:
            folder.mkdir()
        except FileExistsError:
            pass
        _directory(folder)
    return folder


def install() -> Path:
    """Write a new GRIN Review.lua. Never replaces a file, never touches Resolve's settings or projects."""
    try:
        base = cartridge.local(str(target()))
    except ValueError:
        raise ValueError(i18n.t("drp_path")) from None
    try:
        initial = payload()
    except (ValueError, OSError):
        initial = ""    # no usable review yet: the window opens empty and accepts pasted notes
    text = script(initial)
    path = _prepare(base) / NAME
    try:
        with path.open("x", encoding="ascii", newline="\n") as f:
            f.write(text)
    except FileExistsError:
        raise ValueError(i18n.t("drp_exists")) from None
    return path
