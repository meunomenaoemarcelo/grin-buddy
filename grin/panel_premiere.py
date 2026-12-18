"""Install the unsigned, per-user Adobe CEP panel only on explicit request."""
import json
import os
from pathlib import Path
import stat
import sys

from grin import cartridge, i18n

SOURCE = Path(__file__).resolve().parent / "panels" / "premiere"
BUNDLE = "org.grinbuddy.premiere"


def target():
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        base = Path(os.environ["APPDATA"])
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        raise ValueError(i18n.t("cep_path"))
    return base / "Adobe/CEP/extensions" / BUNDLE


def _prepare(folder):
    if ".." in folder.parts:
        raise ValueError(i18n.t("cep_path"))
    for path in reversed(folder.parents):
        try:
            info = path.lstat()
        except FileNotFoundError:
            path.mkdir()
            info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(i18n.t("cep_path"))
    try:
        folder.mkdir()
    except FileExistsError:
        raise ValueError(i18n.t("cep_exists")) from None


def install() -> Path:
    """Copy a complete, localized bundle. Never change CEP preferences or existing files."""
    folder = cartridge.local(str(target()))
    # Validate assets before creating any directory. Publish the manifest last.
    assets = {name: (SOURCE / name).read_bytes() for name in ("index.html", "panel.css", "panel.js")}
    strings = {key[4:]: i18n.t(key) for key in i18n.WORDS if key.startswith("cep_")}
    assets["labels.js"] = ("var GRIN_LABELS = " + json.dumps(strings) + ";\n").encode("ascii")
    host = (SOURCE / "host.jsx").read_text("ascii")
    assets["host.jsx"] = host.replace('"@confirm@"', json.dumps(strings["confirm"])).encode("ascii")
    assets["CSXS/manifest.xml"] = (SOURCE / "CSXS/manifest.xml").read_bytes()
    _prepare(folder)
    (folder / "CSXS").mkdir()
    for name, data in assets.items():
        with (folder / name).open("xb") as dest:
            dest.write(data)
    return folder
