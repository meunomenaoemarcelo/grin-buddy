"""Per-cartridge review index. The reviews themselves remain the source of note text."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import stat

from grin import cartridge, store

LIMIT = 16 * 1024 * 1024
FRAME_LIMIT = 8 * 1024 * 1024


def context():
    """Capture the cartridge and its key together. Invalid cartridges must not expose standalone notes."""
    if not (store.home() / "active.json").exists():
        return None, None
    now = cartridge.active()
    return (now, now[1]["id"]) if now else (None, "")


def scope():
    return context()[1]


def _index(project):
    if project is None:
        return store.home() / "latest-review.json"
    if not re.fullmatch(r"[a-f0-9]{32}", project):
        raise ValueError("Invalid cartridge")
    return store.home() / f"reviews-{project}.json"


def _folders(index):
    folders = index.get("folders", [index.get("folder")])
    if isinstance(folders, list):
        return [f for f in folders if isinstance(f, str)]
    return []


def _load(path):
    data = store.read(path, limit=LIMIT)
    if (not data and path.exists()) or not isinstance(data.get("folders", []), list):
        raise ValueError("Unreadable review index")
    resolved = data.get("resolved", [])
    if not isinstance(resolved, list) or not all(isinstance(uid, str) for uid in resolved):
        raise ValueError("Unreadable review index")
    return data


def _save(path, data):
    if len(json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")) > LIMIT:
        raise ValueError("Review index too large")
    store.write(path, data)


def remember(project, folder):
    path = _index(project)
    folder = str(folder.absolute())
    with store.locked(path):
        data = _load(path)
        older = [f for f in _folders(data) if f != folder]
        _save(path, data | dict(folder=folder, folders=[folder, *older]))


def _read(folder, project):
    try:
        path = cartridge.local(folder)
        root = (store.home() / "reviews").absolute()
        if path.parent != root or path.name == "..":
            return None
        # A junction may redirect to a network share. Check before descending.
        for directory in (root, path):
            info = directory.lstat()
            if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return None
    except (ValueError, OSError, RuntimeError):
        return None
    data = store.read(path / "review.json", limit=LIMIT)
    if data and data.get("project_id") == project:
        return data | dict(folder=folder)


def latest_for(project):
    if project == "":
        return None
    index = store.read(_index(project), limit=LIMIT)
    return _read(index.get("folder"), project)


def frame(folder, value):
    """Absolute path of a still saved with the review, or None.

    review.json is data. Only frames/<name>.jpg|jpeg|png directly inside the review folder counts,
    and never through a link or junction."""
    if not isinstance(folder, str) or not isinstance(value, str):
        return None
    match = re.fullmatch(r"frames/([A-Za-z0-9_-]{1,64}\.(?:jpe?g|png))", value.replace("\\", "/"), re.IGNORECASE)
    if not match:
        return None
    path = Path(folder) / "frames" / match.group(1)
    try:
        for item, kind in ((path.parent, stat.S_ISDIR), (path, stat.S_ISREG)):
            info = item.lstat()
            if not kind(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return None
        if info.st_size > FRAME_LIMIT:
            return None
    except (OSError, ValueError):
        return None
    return str(path)


def _notes(review, done, rich=False):
    notes, video = review.get("notes"), review.get("video")
    if not isinstance(notes, list) or not isinstance(video, str):
        return
    created = review.get("created") if isinstance(review.get("created"), str) else ""
    seen = Counter()
    for note in notes:
        if not isinstance(note, dict) or not isinstance(note.get("text"), str):
            continue
        t = note.get("t")
        if not store.finite(t) or not 0 <= t <= 1e6:
            continue
        # A re-save can reorder notes. An edited note should reopen, unlike an unchanged one.
        key = (float(t), note["text"])
        seen[key] += 1
        identity = (review["folder"], video, key, seen[key])
        uid = sha256(json.dumps(identity).encode()).hexdigest()
        row = dict(id=uid, text=note["text"], t=float(t), video=video, resolved=uid in done)
        if rich:
            row |= dict(folder=review["folder"], created=created[:40], frame=frame(review["folder"], note.get("frame")))
        yield row


def _rows(index, project, rich=False):
    resolved = index.get("resolved", [])
    done = {r for r in resolved if isinstance(r, str)} if isinstance(resolved, list) else set()
    for folder in _folders(index):
        review = _read(folder, project)
        if review:
            yield from _notes(review, done, rich)


def items(include_resolved=False):
    """Newest reviews first, notes within each cut in timeline order."""
    project = scope()
    if project == "":
        return []
    index = store.read(_index(project), limit=LIMIT)
    return [row for row in _rows(index, project) if include_resolved or not row["resolved"]]


def entries():
    """Every note, done or not, for the history browser. Same order and ids as items(), plus
    folder (the review), created (when it was saved) and frame (a local still, or None)."""
    project = scope()
    if project == "":
        return []
    index = store.read(_index(project), limit=LIMIT)
    return list(_rows(index, project, rich=True))


def set_resolved(id: str, resolved: bool) -> None:
    """Only accept an existing note in the current cartridge."""
    if not isinstance(id, str) or not isinstance(resolved, bool):
        raise ValueError("Invalid note or status")
    project = scope()
    path = _index(project)
    with store.locked(path):
        index = _load(path)
        if not any(row["id"] == id for row in _rows(index, project)):
            raise ValueError("Unknown note")
        done = set(index.get("resolved", []))
        if resolved:
            done.add(id)
        else:
            done.discard(id)
        _save(path, index | dict(resolved=sorted(done)))
