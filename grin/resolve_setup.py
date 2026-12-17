"""Copies the two GRIN scripts to the folder Resolve lists under Workspace > Scripts."""
import os
from pathlib import Path
import shutil
import sys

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
    return [Path(shutil.copyfile(f, folder / f.name)) for f in sorted(SOURCE.glob("*.lua"))]
