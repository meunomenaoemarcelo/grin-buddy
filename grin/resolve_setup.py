"""Copies the two GRIN scripts to the folder Resolve lists under Workspace > Scripts."""
import os
from pathlib import Path
import sys

from grin import i18n, store

SOURCE = Path(__file__).resolve().parent / "resolve"


def target():
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "Blackmagic Design/DaVinci Resolve/Support/Fusion"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion"
    return Path.home() / ".local/share/DaVinciResolve/Fusion"


def install(base=None):
    base = Path(base) if base else target()
    if not base.is_dir():
        raise ValueError(f"DaVinci Resolve was not found here: {base}")
    folder = base / "Scripts" / "Utility"
    folder.mkdir(parents=True, exist_ok=True)
    installed = []
    for source in sorted(SOURCE.glob("*.lua")):
        script = source.read_text("utf-8")
        for key in ("resolve_no_read", "resolve_no_write"):
            message = i18n.t(key).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            script = script.replace(f"@{key}@", message)
        store.write_text(folder / source.name, script)
        installed.append(folder / source.name)
    return installed
