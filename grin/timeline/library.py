"""One folder per video in <GRIN folder>/timeline/<id>/:

timeline.json    the current version       candidate.json  a new version waiting for the person's decision
comments.json    what the person wrote     answers.json    what agents answered on the current version
decisions.json   accepted and rejected     frames/         what was on screen at each comment
cuts/            one sketched cut per version (see cuts.py)
"""
import hashlib
import json
import logging
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import uuid

from grin import safety, store
from grin.i18n import tl as say

LONGEST = 5000
STATES = ("open", "resolved", "deleted")
QUIET = dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
             | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
ONE_FRAME = threading.Lock()    # several comments in a row must not take over the computer


class Conflict(ValueError):
    """The page is looking at something that already changed."""


def home():
    return store.folder("timeline")


def load(file, default=None):
    """The JSON in a file, or default when there is no file. A damaged file raises: it is never taken for an empty one."""
    for attempt in range(10):
        try:
            return json.loads(Path(file).read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return default
        except PermissionError:    # Windows: another process is swapping the file right now
            if attempt == 9:
                raise
            time.sleep(0.05)


def locked(folder):
    """The server and `grin timeline` are different processes: one change at a time. Not reentrant."""
    return store.locked(folder / "timeline.json", wait=10)


def find(name):
    """The folder of a video, or None."""
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", name):
        return None
    folder = home() / name
    return folder if (folder / "timeline.json").is_file() else None


def every():
    return [d for d in sorted(home().iterdir()) if find(d.name)]


def named(value):
    """Versions and codes become file names, and any program can write these JSON files: no path gets through."""
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("name")
    return value


def timeline(folder):
    tl = load(folder / "timeline.json")
    named(tl["version"])
    return tl


def comments(folder):
    items = load(folder / "comments.json", [])
    if not isinstance(items, list) or any(not {"id", "t", "text", "state", "version"} <= set(c) for c in items):
        raise ValueError("comments.json")
    for c in items:
        named(c["id"]), named(c["version"])
    return items


def candidate(folder, tl):
    new = load(folder / "candidate.json")
    if new:
        named(new["version"])
    return new if new and new["version"] != tl["version"] else None    # same as current: accepted, only the file is left


def media(tl):
    """The file the page plays: the light copy, when there is one."""
    file = tl.get("proxy") or tl["file"]
    if safety.network_path(file):
        raise FileNotFoundError(file)
    return Path(file)


def block_at(t, blocks):
    return next((b for b in reversed(blocks) if t >= b["start"]), blocks[0] if blocks else None)


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def refresh(folder, tl, items):
    """Update NOTES.md. The JSON is what counts, so a failure here only becomes a warning."""
    from grin.timeline import notes
    try:
        notes.export(folder, tl, items)
    except (OSError, ValueError, KeyError, TypeError):
        logging.getLogger("grin").warning("NOTES.md was not updated", exc_info=True)
        return dict(notice=say("s_notes_failed"))
    return {}


# ---- Answers from agents

def fingerprint(c):
    """An answer is worth something only for the comment as it was when the agent read it."""
    parts = [c.get(k) for k in ("id", "text", "t", "t_end", "version", "reopened", "revision")]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def with_answers(folder, items, tl):
    """Answers that came with the version, and later ones. They count until the person says "Not yet"."""
    answers = dict(tl.get("answers", {}))
    for i, a in load(folder / "answers.json", {}).items():
        if i not in answers or a["when"] > answers[i]["when"]:
            answers[i] = a

    def current(c):
        a = answers.get(c["id"])
        return a and a["when"] > c.get("reopened", 0) and a["rev"] == fingerprint(c)
    return [dict(c, answer=answers[c["id"]]) if current(c) else c for c in items]


def answer(folder, code, text):
    """An agent says what it changed. This never closes the comment: the person does. True if it went to the new version."""
    text = str(text).strip()
    if not text or len(text) > LONGEST:
        raise ValueError(say("s_empty") if not text else say("s_long", LONGEST))
    with locked(folder):
        tl, items = timeline(folder), comments(folder)
        c = next((c for c in items if c["id"] == code), None)
        if not c:
            raise ValueError(say("s_no_comment"))
        new = dict(text=text, when=time.time(), revision=c.get("revision"), rev=fingerprint(c))
        cand = candidate(folder, tl)
        if cand:
            cand.setdefault("answers", {})[code] = new
            store.write(folder / "candidate.json", cand)
        else:
            store.write(folder / "answers.json", load(folder / "answers.json", {}) | {code: new})
        refresh(folder, tl, items)
        return bool(cand)


# ---- Versions

def entry(action, before, new):
    return dict(id=uuid.uuid4().hex[:12], action=action, when=now(), before=before, candidate=new)


def undoable(folder, tl):
    """The last decision, if it can still be undone."""
    past = load(folder / "decisions.json", [])
    if not past or past[-1]["action"] == "replaced" or candidate(folder, tl):
        return None
    expected = past[-1]["candidate" if past[-1]["action"] == "accept" else "before"]["version"]
    return past[-1] if tl["version"] == expected else None


def decide(folder, data):
    """Accept, reject or undo. The current version changes in a single write, the one of timeline.json: if anything
    stops halfway, either version is whole. A candidate equal to the current version is ignored (see candidate)."""
    act = {"accept": _choose, "reject": _choose, "revert": _revert}.get(data.get("action"))
    if not act:
        raise ValueError(say("s_request"))
    with locked(folder):
        tl = act(folder, data, timeline(folder))
        return dict(ok=True, **refresh(folder, tl, comments(folder)))


def _choose(folder, data, tl):
    new = candidate(folder, tl)
    if not new or (data.get("version"), data.get("current")) != (new["version"], tl["version"]):
        raise Conflict(say("s_changed"))
    store.write(folder / "decisions.json", load(folder / "decisions.json", []) + [entry(data["action"], tl, new)])
    if data["action"] == "accept":
        tl = dict(new, answers={**tl.get("answers", {}), **new.get("answers", {})})
        store.write(folder / "timeline.json", tl)
    (folder / "candidate.json").unlink()
    return tl


def _revert(folder, data, tl):
    last = undoable(folder, tl)
    if not last or data.get("decision") != last["id"]:
        raise Conflict(say("s_no_undo"))
    accepted = last["action"] == "accept"
    if accepted and not media(last["before"]).is_file():
        raise ValueError(say("s_old_file"))
    store.write(folder / "candidate.json", last["candidate"])
    if accepted:
        tl = last["before"]
        store.write(folder / "timeline.json", tl)
    store.write(folder / "decisions.json", load(folder / "decisions.json")[:-1])
    return tl


def install(folder, tl):
    """The first time, it becomes the current version. Later, a new version that the person accepts or rejects."""
    with locked(folder):
        old = timeline(folder) if (folder / "timeline.json").is_file() else None
        if not old:
            return store.write(folder / "timeline.json", tl)
        if old["version"] == tl["version"]:
            raise ValueError(say("s_same"))
        waiting = candidate(folder, old)
        if waiting and waiting["version"] == tl["version"]:
            tl["answers"] = waiting.get("answers", {})
        elif waiting:
            past = load(folder / "decisions.json", [])
            store.write(folder / "decisions.json", past + [entry("replaced", old, waiting)])
        store.write(folder / "candidate.json", tl)
        refresh(folder, old, comments(folder))


# ---- Comments

def comment(folder, data):
    """Create or change a comment. Returns it, as the page shows it."""
    with locked(folder):
        current, items = timeline(folder), comments(folder)
        tl = _commented(folder, current, data)
        c, new = _pick(items, tl, data)
        before = fingerprint(c)
        old = with_answers(folder, [c], current)[0].get("answer") or {}
        _set_time(c, tl, data)
        if data.get("not_yet"):
            c.setdefault("history", []).append(dict(version=c["version"], answer=old.get("text")))
            c.update(state="open", version=tl["version"], file=Path(tl["file"]).name, reopened=time.time())
        _set_text(c, data)
        if fingerprint(c) != before:
            c["revision"] = uuid.uuid4().hex
            if not data.get("id"):
                c["sent"] = c["revision"]
        c["changed"] = now()
        if new:
            items.append(c)
        wanted = _frames(folder, c, new, data)
        store.write(folder / "comments.json", items)
        warning = refresh(folder, current, items)
        shown = with_answers(folder, [c], current)[0]
    if wanted and c["version"] == tl["version"]:
        threading.Thread(target=keep_frames, args=(folder, media(tl), wanted), daemon=True).start()
    return dict(shown, **warning)


def _commented(folder, current, data):
    """The version the person was watching: the current one or the new one."""
    new = candidate(folder, current)
    if new and data.get("version") == new["version"]:
        if data.get("not_yet") or data.get("state") == "resolved":
            raise ValueError(say("s_decide_first"))
        return new
    if data.get("version") != current["version"]:
        raise Conflict(say("s_new_version"))
    return current


def _pick(items, tl, data):
    if data.get("id"):
        c = next((c for c in items if c["id"] == data["id"]), None)
        if not c:
            raise ValueError(say("s_no_comment"))
        # The page says which text it was showing, so two windows do not silently replace each other.
        if ("revision" in data and data["revision"] != c.get("revision")) or data.get("was", c["state"]) != c["state"]:
            raise Conflict(say("s_comment_changed"))
        return c, False
    # The page repeats the same key when it does not know whether a comment arrived.
    key = str(data.get("key") or uuid.uuid4().hex)[:40]
    c = next((c for c in items if c.get("key") == key), None)
    if c and (c["state"] != "open" or c.get("sent") != c.get("revision")):    # changed after it arrived
        raise Conflict(say("s_comment_changed"))
    return c or dict(id=uuid.uuid4().hex[:12], key=key, file=Path(tl["file"]).name, t=0.0, text="", state="open",
                     version=tl["version"], created=now()), c is None


def _set_time(c, tl, data):
    last = tl["duration"] + 1
    if "t" in data:
        t = float(data["t"])
        if not 0 <= t <= last:
            raise ValueError(say("s_time"))
        c["t"] = round(t, 6)
        c["block"] = (block_at(round(t, 2), tl["blocks"]) or {}).get("title", "")
        c.pop("t_end", None)
    if data.get("t_end") is not None:
        end = round(float(data["t_end"]), 6)
        if not c["t"] < end <= last:
            raise ValueError(say("s_range"))
        c["t_end"] = end


def _set_text(c, data):
    if "text" in data:
        c["text"] = str(data["text"]).strip()
        if len(c["text"]) > LONGEST:
            raise ValueError(say("s_long", LONGEST))
    if not c["text"]:
        raise ValueError(say("s_empty"))
    if "state" in data:
        if data["state"] not in STATES:
            raise ValueError(say("s_request"))
        c["state"] = data["state"]


# ---- What was on screen

def frame_file(folder, c, t):
    """Version and time are in the name, so a comment moved to another moment never points to the old picture."""
    return folder / "frames" / f"{c['id']}-{c['version']}-{t:.6f}.jpg"


def _frames(folder, c, new, data):
    """The pictures to take, with the exact time: a rounded one can fall on the next frame. Written in the comment
    too, so they are taken later if GRIN closes before."""
    wanted = [(frame_file(folder, c, c["t"]), float(data.get("t", 0)))] if new or "t" in data else []
    if data.get("t_end") is not None:
        wanted.append((frame_file(folder, c, c["t_end"]), float(data["t_end"])))
    if wanted:
        valid = {frame_file(folder, c, t).name for t in (c["t"], c.get("t_end")) if t is not None}
        c["frames"] = ({n: t for n, t in c.get("frames", {}).items() if n in valid}
                       | {f.name: t for f, t in wanted})
    return wanted


def grab(video, t):
    """The frame the player shows at t, as JPEG: the last one that starts up to t. None if ffmpeg cannot."""
    program = safety.find_program("ffmpeg")
    for back in (1, 30) if program else ():    # 30: a video that spends seconds on one frame, or t after the last one
        start = max(0, t - back)
        # select instead of -t on the output, which rounds to the frame grid and lets the next frame in.
        out = subprocess.run([program, "-v", "error", "-nostdin", "-threads", "2", "-ss", f"{start:.6f}",
                              "-t", f"{t - start + 0.5:.6f}", "-i", str(video), "-map", "0:V:0",
                              "-vf", f"select=lte(t\\,{t - start + 0.0001:.6f})", "-fps_mode", "passthrough",
                              "-q:v", "2", "-f", "image2pipe", "-c:v", "mjpeg", "-"],
                             capture_output=True, timeout=60, **QUIET)
        i = out.stdout.rfind(b"\xff\xd8\xff")    # every frame up to t comes out; the last one counts
        if out.returncode == 0 and i >= 0:
            return out.stdout[i:]
    return None


def keep_frames(folder, video, wanted):
    """Runs after the comment is saved. If it fails, the comment only goes without a picture."""
    for file, t in wanted:
        try:
            with ONE_FRAME:
                picture = grab(video, t)
            if picture:
                with locked(folder):
                    file.parent.mkdir(exist_ok=True)
                    tmp = file.with_suffix(".tmp")
                    tmp.write_bytes(picture)
                    tmp.replace(file)
                    refresh(folder, timeline(folder), comments(folder))
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            print("GRIN Timeline: a frame was not saved", file=sys.stderr)


def missing_frames():
    """On start: pictures that were never taken because GRIN closed right after the comment."""
    for folder in every():
        try:
            tl = timeline(folder)
            wanted = [(folder / "frames" / n, t) for c in comments(folder)
                      if c["version"] == tl["version"] and c["state"] != "deleted"
                      for n, t in c.get("frames", {}).items()
                      if Path(n).name == n and not (folder / "frames" / n).is_file()]
            keep_frames(folder, media(tl), wanted)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue    # one damaged video must not stop the others
