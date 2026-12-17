"""The progress protocol: one small JSON file per job in <home>/progress.

Any script, render or AI agent can write these files. The frog only reads them.
"""
import hashlib
import math
import os
from pathlib import Path
import re
import time

from grin import store

STATES = ("running", "ok", "error")
STALE = 10 * 60       # no news for this long: "stopped reporting"
KEEP = 30 * 60        # finished jobs stay on screen this long


def output_key(path):
    """Compare local outputs without publishing their paths."""
    return hashlib.sha256(os.fsencode(os.path.normcase(os.path.abspath(path)))).hexdigest()[:24]


def valid_id(value):
    """Safe as a file name on every system."""
    return (isinstance(value, str) and re.fullmatch(r"[\w][\w .-]{0,79}", value) is not None
            and value[-1] not in " ." and not re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", value))


def mark(id, name=None, pct=None, step="", state="running", eta=None, source="script"):
    """Publish progress. Call it again with the same id to update it."""
    if not valid_id(id):
        raise ValueError("id: use letters, numbers, spaces, dots, dashes and underscores (up to 80)")
    if state not in STATES:
        raise ValueError("state must be running, ok or error")
    if pct is not None and (isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0 <= pct <= 100):
        raise ValueError("pct must be a number from 0 to 100")
    path = store.folder("progress") / f"{id}.json"
    old, now = store.read(path), time.time()
    if old.get("state") != "running" or not isinstance(old.get("started"), (int, float)):
        old = {}
    started = old.get("started", now)
    first = old.get("first") if isinstance(old.get("first"), list) and len(old["first"]) == 2 else None
    if pct is not None and (not first or pct < first[1]):
        first = [now, pct]
    if state != "running":
        eta = None
    elif eta is None and pct is not None and first and pct > first[1] and now > first[0]:
        eta = (100 - pct) * (now - first[0]) / (pct - first[1])
    data = dict(id=id, name=str(name or old.get("name") or id)[:120], pct=pct, step=str(step or "")[:200],
                state=state, started=started, updated=now, eta=None if eta is None else max(0, round(eta)),
                source=str(source)[:40], pid=os.getpid())
    if first:
        data["first"] = first
    store.write(path, data)
    return data


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def items(now=None):
    """Valid jobs, the running ones first. Old finished jobs are left out, never deleted here."""
    now = now or time.time()
    found = []
    enabled = None
    for path in store.folder("progress").glob("*.json"):
        d = store.read(path)
        if d.get("state") not in STATES or not _number(d.get("started")) or not _number(d.get("updated")):
            continue
        if d["state"] == "running" and d.get("source") in ("handbrake", "blender", "obs"):
            if enabled is None:
                from grin import adapters
                enabled = adapters.choices()
            if d["source"] not in enabled:
                continue
        age = now - d["updated"]
        if d["state"] != "running" and age > KEEP or age > 24 * 3600:
            continue
        pct = d.get("pct") if _number(d.get("pct")) and 0 <= d["pct"] <= 100 else None
        eta = d.get("eta") if _number(d.get("eta")) and d["eta"] >= 0 else None
        found.append(dict(id=path.stem, name=str(d.get("name") or path.stem)[:120], pct=pct,
                          step=str(d.get("step") or "")[:200], state=d["state"], started=d["started"],
                          updated=d["updated"], eta=None if eta is None else max(0, eta - age),
                          source=str(d.get("source") or "")[:40], stale=d["state"] == "running" and age > STALE))
    order = {"running": 0, "error": 1, "ok": 2}
    return sorted(found, key=lambda d: (order[d["state"]], -d["updated"]))


def dismiss(id):
    if valid_id(id):
        (store.folder("progress") / f"{id}.json").unlink(missing_ok=True)


def duration(seconds):
    s = max(0, int(seconds))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    return f"{s // 3600} h {s % 3600 // 60:02} min"
