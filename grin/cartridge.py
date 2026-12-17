"""Cartridges: a .grin file that points to a project and remembers where you stopped. No media is copied."""
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess
import sys
from uuid import uuid4

from grin import store

KINDS = {".prproj": "Premiere", ".drp": "Resolve", ".aep": "After Effects", ".fcpbundle": "Final Cut",
         ".kdenlive": "Kdenlive", ".blend": "Blender", ".veg": "Vegas"}
SKIP = {"node_modules", "cache", "media cache", "adobe premiere pro auto-save"}


def check(ok, why="This .grin file is not valid"):
    if not ok:
        raise ValueError(why)


def local(value):
    """A local absolute path. Network paths are refused before touching the disk."""
    check(isinstance(value, str) and 1 < len(value) <= 4096 and value.isprintable(), "Invalid path")
    check(not value.startswith(("\\\\", "//")), "Network paths are not supported")
    path = Path(value)
    check(path.is_absolute(), "Use a full path")
    return path


def validate(d):
    check(d.get("grin") == 1 and isinstance(d.get("id"), str) and re.fullmatch(r"[a-f0-9]{32}", d["id"]))
    check(isinstance(d.get("name"), str) and d["name"].strip() and len(d["name"]) <= 120 and d["name"].isprintable())
    root = local(d.get("folder"))
    check(isinstance(d.get("projects"), list) and len(d["projects"]) <= 200)
    for p in d["projects"]:
        p = local(p)
        check(p.suffix.lower() in KINDS and p.is_relative_to(root) and ".." not in p.parts)
    for key in ("stopped", "next"):
        check(isinstance(d.get(key), str) and len(d[key]) <= 500)
    check(isinstance(d.get("decisions"), list) and len(d["decisions"]) <= 500)
    check(all(isinstance(x, dict) and isinstance(x.get("text"), str) and isinstance(x.get("when"), str)
              for x in d["decisions"]))
    return d


def discover(root):
    """Editing projects in the folder and one level below, newest first."""
    found = []
    for base in [root, *(p for p in root.iterdir() if p.is_dir() and p.name.lower() not in SKIP
                         and not p.name.startswith("."))]:
        try:
            found += [p for p in base.iterdir() if p.suffix.lower() in KINDS]
        except OSError:
            continue
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)[:200]


def library():
    return store.folder("cartridges")


def every():
    for path in sorted(library().glob("*.grin")):
        try:
            yield path, validate(store.read(path))
        except ValueError:
            continue


def create(path):
    """From a project folder or an editing file. The same folder reuses its cartridge."""
    path = local(str(path))
    check(path.exists(), f"Not found: {path}")
    if path.is_file() and path.suffix.lower() == ".grin":
        validate(store.read(path))
        return path
    check(path.is_dir() or path.suffix.lower() in KINDS, "Drop a project folder, an editing project or a .grin file")
    root = path.parent if path.suffix.lower() in KINDS else path
    for file, d in every():
        if Path(d["folder"]) == root:
            return file
    d = validate(dict(grin=1, id=uuid4().hex, name=(root.name or "Project")[:120], folder=str(root),
                      projects=[str(p) for p in discover(root)], stopped="", next="", decisions=[],
                      created=datetime.now().astimezone().isoformat(timespec="seconds")))
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", d["name"])[:60].strip(" .") or "Project"
    names = [base + ".grin"] + [f"{base} {n}.grin" for n in range(2, 100)]
    file = next(library() / n for n in names if not (library() / n).exists())
    store.write(file, d)
    return file


def insert(file):
    validate(store.read(file))
    store.write(store.home() / "active.json", dict(file=str(file)))


def eject():
    (store.home() / "active.json").unlink(missing_ok=True)


def active():
    """(file, cartridge) or None."""
    value = store.read(store.home() / "active.json").get("file")
    try:
        file = local(value)
        return file, validate(store.read(file))
    except ValueError:
        return None


def note(kind, text):
    """kind: stopped, next or decision. Writes to the cartridge that was active when it was called."""
    text = " ".join(str(text).split())[:500]
    now = active()
    check(now, "No cartridge inserted")
    file = now[0]
    with store.locked(file):    # an agent and the frog may write decisions at the same time
        d = validate(store.read(file))
        if kind == "decision":
            check(text, "Write the decision")
            d["decisions"] = (d["decisions"] + [dict(text=text, when=datetime.now().isoformat(timespec="minutes"))])[-500:]
        elif kind in ("stopped", "next"):
            d[kind] = text
        else:
            check(False, "Unknown note")
        store.write(file, validate(d))


def current_project(d):
    found = [p for p in map(Path, d["projects"]) if p.exists()]
    try:
        found += [p for p in discover(Path(d["folder"])) if p not in found]
    except OSError:
        pass
    return max(found, key=lambda p: p.stat().st_mtime, default=None)


def open_path(path):
    """Only from a click: a folder, or a file whose type is an editing project."""
    path = local(str(path))
    check(path.is_dir() or path.suffix.lower() in KINDS, "GRIN only opens folders and editing projects")
    check(path.exists(), f"Not found: {path}")
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
