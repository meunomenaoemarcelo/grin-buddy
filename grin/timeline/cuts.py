"""The cut the person sketches on the Timeline: tracks and clips over the finished video, counted in frames.

The video is not touched. Each version keeps its own cut in cuts/<version>.json. The thumbnails and the waveform of
the timeline are made here too, once per version and at low priority.
"""
from array import array
import math
import re
import subprocess
import threading
import uuid

from grin import safety, store
from grin.i18n import tl as say
from grin.timeline import library

TRACKS = ("V3", "V2", "V1", "A1", "A2", "A3")
SWITCHES = ("mute", "solo", "lock", "hidden")
MOST = 2000
ONE = threading.Lock()    # one pass over a video at a time
BUSY = threading.Lock()
WORKING, FAILED = set(), set()


def fps(tl):
    a, b = tl["fps"].split("/")
    return float(a) / float(b)


def frames(tl):
    return max(1, round(tl["duration"] * fps(tl)))


def cut_file(folder, tl):
    return folder / "cuts" / f"{library.named(tl['version'])}.json"


def untouched(tl):
    """One picture clip and one sound clip per block, linked."""
    rate, last, clips, blocks = fps(tl), frames(tl), [], tl["blocks"]
    for i, b in enumerate(blocks):
        start = min(last - 1, round(b["start"] * rate))
        end = last if i + 1 == len(blocks) else min(last, round(blocks[i + 1]["start"] * rate))
        if end <= start:
            continue
        for track in ("V1", "A1"):
            clips.append(dict(id=f"b{i}{track[0].lower()}", track=track, kind="media", start=start, dur=end - start,
                              source=start, speed=1, db=0, fadeIn=0, fadeOut=0, dissolve=0, off=False, group=f"g{i}",
                              title=b["title"], note=""))
    return dict(rev=0, tracks=[dict(id=t, **dict.fromkeys(SWITCHES, False)) for t in TRACKS], clips=clips)


def load(folder, tl):
    return library.load(cut_file(folder, tl)) or untouched(tl)


# ---- Checking what the page sent: known fields, finite numbers, inside the video, no overlap in a track

def wrong(what):
    return ValueError(say("s_cut", what))


def number(clip, name, low, high, whole=True):
    v = clip.get(name)
    if not store.finite(v) or not low <= v <= high or whole and v != int(v):
        raise wrong(name)
    return int(v) if whole else round(float(v), 4)


def check_tracks(tracks):
    if not isinstance(tracks, list) or not 2 <= len(tracks) <= 16:
        raise wrong("tracks")
    out = []
    for t in tracks:
        if not isinstance(t, dict) or not re.fullmatch(r"[VA][1-9]", str(t.get("id"))) or t["id"] in [x["id"] for x in out]:
            raise wrong("track")
        out.append(dict(id=t["id"], **{k: t.get(k) is True for k in SWITCHES}))
    if not {"V1", "A1"} <= {t["id"] for t in out}:
        raise wrong("track")
    return out


def check_clip(c, tracks, tl):
    last, rate = frames(tl), fps(tl)
    limit = int(max(last * 20, rate * 3600))
    if not isinstance(c, dict) or c.get("track") not in tracks or c.get("kind") not in ("media", "text", "slot"):
        raise wrong("clip")
    if not re.fullmatch(r"[a-z0-9]{1,24}", str(c.get("id"))) or not re.fullmatch(r"[a-z0-9]{0,24}", str(c.get("group") or "")):
        raise wrong("id")
    if c["kind"] == "text" and c["track"][0] != "V":
        raise wrong("text")
    r = dict(id=c["id"], track=c["track"], kind=c["kind"], start=number(c, "start", 0, limit),
             dur=number(c, "dur", 1, limit), source=number(c, "source", 0, last, False),
             speed=number(c, "speed", 0, 10, False), db=number(c, "db", -60, 15, False))
    if c["kind"] == "media" and (0 < r["speed"] < 0.1 or r["source"] + r["dur"] * r["speed"] > last + 1.5):
        raise wrong("source")
    r.update({k: number(c, k, 0, r["dur"]) for k in ("fadeIn", "fadeOut", "dissolve")})
    return r | dict(off=c.get("off") is True, group=str(c.get("group") or ""), title=str(c.get("title") or "")[:200],
                    note=str(c.get("note") or "")[:1000])


def check(cut, tl):
    tracks, clips = check_tracks(cut.get("tracks")), cut.get("clips")
    if not isinstance(clips, list) or len(clips) > MOST:
        raise wrong("clips")
    names = [t["id"] for t in tracks]
    clips = [check_clip(c, names, tl) for c in clips]
    if len({c["id"] for c in clips}) != len(clips):
        raise wrong("id")
    end = dict.fromkeys(names, 0)
    for c in sorted(clips, key=lambda c: c["start"]):
        if c["start"] < end[c["track"]]:
            raise wrong(c["track"])
        end[c["track"]] = c["start"] + c["dur"]
    return dict(tracks=tracks, clips=clips)


def save(folder, data):
    with library.locked(folder):
        tl = library.timeline(folder)
        target = next((x for x in (tl, library.candidate(folder, tl)) if x and x["version"] == data.get("version")), None)
        if not target:
            raise library.Conflict(say("s_new_version"))
        rev = load(folder, target)["rev"]
        if data.get("rev") != rev:
            raise library.Conflict(say("s_other_window"))
        store.write(cut_file(folder, target), dict(version=target["version"], rev=rev + 1, when=library.now(),
                                                   fps=target["fps"], **check(data, target)))
        return dict(rev=rev + 1, **library.refresh(folder, tl, library.comments(folder)))


def changed(cut, tl):
    """Splits that change nothing count too: they may ask for a cut point."""
    def shape(x):
        return sorted([c["track"], c["kind"], c["start"], c["dur"], round(c["source"], 2), c["speed"], c["db"],
                       c["fadeIn"], c["fadeOut"], c["dissolve"], c["off"], c["note"]] for c in x["clips"])
    return shape(cut) != shape(untouched(tl)) or any(t["mute"] or t["hidden"] or t["solo"] for t in cut["tracks"])


# ---- Thumbnails (one strip of small frames) and waveform

THUMB_W, THUMB_H, THUMB_COLS = 96, 54, 30


def step(tl):
    """Seconds between thumbnails."""
    return max(1.0, tl["duration"] / 600)


def draw_strip(program, video, tmp, tl):
    rows = math.ceil((tl["duration"] / step(tl) + 2) / THUMB_COLS)
    size = f"{THUMB_W}:{THUMB_H}"
    subprocess.run([program, "-y", "-v", "error", "-nostdin", "-threads", "2", "-i", video, "-map", "0:V:0", "-an", "-vf",
                    f"fps=1/{step(tl):.6f}:start_time=0:round=up,scale={size}:force_original_aspect_ratio=increase,"
                    f"crop={size},tile={THUMB_COLS}x{rows}", "-frames:v", "1", "-q:v", "5", str(tmp)],
                   check=True, timeout=900, **library.QUIET)


def draw_peaks(program, video, tmp, _):
    """100 peaks per second, one byte each."""
    with (subprocess.Popen([program, "-v", "error", "-nostdin", "-i", video, "-map", "0:a:0?", "-ac", "1", "-ar", "8000",
                            "-f", "s16le", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **library.QUIET) as run,
          tmp.open("wb") as f):
        while chunk := run.stdout.read(160 * 1000):
            a = array("h", chunk[:len(chunk) // 2 * 2])
            f.write(bytes(min(255, max(max(x), -min(x)) * 255 // 32767) for x in (a[i:i + 80] for i in range(0, len(a), 80))))


def draw(tl, file):
    program = safety.find_program("ffmpeg")
    if not program:
        raise FileNotFoundError("ffmpeg")
    file.parent.mkdir(exist_ok=True)
    tmp = file.with_name(f"making-{uuid.uuid4().hex}{file.suffix}")    # another GRIN may be making the same one
    with ONE:
        if not file.is_file():
            try:
                (draw_strip if file.suffix == ".jpg" else draw_peaks)(program, str(library.media(tl)), tmp, tl)
                if not file.is_file():
                    tmp.replace(file)
            finally:
                tmp.unlink(missing_ok=True)


def strip(folder, tl, name):
    """The file, if it exists. None while it is being made."""
    file = folder / "cuts" / f"{library.named(tl['version'])}-{name}"
    if file.is_file():
        return file
    key = str(file)
    if key in FAILED:
        raise FileNotFoundError(name)

    def work():
        try:
            draw(tl, file)
        except (OSError, ValueError, subprocess.SubprocessError):
            FAILED.add(key)
        finally:
            WORKING.discard(key)
    with BUSY:
        if key not in WORKING:
            WORKING.add(key)
            threading.Thread(target=work, daemon=True).start()
    return None
