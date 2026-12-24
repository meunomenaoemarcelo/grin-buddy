"""Puts a video on the Timeline: checks it, makes a light copy if the browser needs one, listens to the speech and
splits it into blocks. Everything happens on this computer."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
import uuid

from grin import review, safety, store
from grin.i18n import tl as say
from grin.timeline import library

TYPES = "*.mp4 *.mov *.mkv *.m4v *.avi *.webm *.mxf *.mts *.m2ts *.wmv"
LONG = 4 * 3600    # the whole sound goes to memory; above this, blocks follow the scenes
SMALL_WORDS = "a|o|e|as|os|um|uma|de|da|do|que|em|no|na|com|por|para|the|of|and|to"


class Stopped(Exception):
    """The person canceled."""


class Job:
    """One video being added, seen from the page."""

    def __init__(self, name):
        self.info = dict(name=name, state="working", stage=say("a_start"), pct=None)
        self.stop = threading.Event()

    def step(self, stage, pct=None):
        if self.stop.is_set():
            raise Stopped
        self.info = dict(self.info, stage=stage, pct=None if pct is None else max(0, min(99, int(pct))))

    def run(self, video, title):
        try:
            name, message = add(video, title, self.step)
            self.info = dict(self.info, state="ready", id=name, message=message, stage=say("a_ready"), pct=100)
        except Stopped:
            self.info = dict(self.info, state="canceled", stage=say("a_canceled"), pct=None)
        except ValueError as e:
            self.info = dict(self.info, state="error", stage=str(e), pct=None)
        except Exception as e:    # the speech library can fail in ways of its own; the page must hear about it
            self.info = dict(self.info, state="error", stage=say("a_failed", f"{type(e).__name__}: {str(e)[:200]}"), pct=None)


def tool(name):
    program = safety.find_program(name)
    if not program:
        raise ValueError(say("a_ffmpeg"))
    return program


# ---- The file

def inspect(video):
    """(picture stream, sound stream or None, seconds, bits per second)"""
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", str(video)],
                         capture_output=True, timeout=60, **library.QUIET).stdout
    try:
        d = json.loads(out or b"{}")
        streams, seconds = d.get("streams", []), float(d.get("format", {}).get("duration") or 0)
    except ValueError:
        streams, seconds = [], 0
    picture = next((s for s in streams if s.get("codec_type") == "video"
                    and not s.get("disposition", {}).get("attached_pic")), None)
    if not picture or seconds < 1 or not re.fullmatch(r"[1-9]\d*/[1-9]\d*", picture.get("r_frame_rate", "")):
        raise ValueError(say("a_unreadable"))
    sound = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return picture, sound, seconds, int(d["format"].get("bit_rate") or 0)


def needs_copy(video, picture, sound, rate):
    """Browsers play 8-bit H.264 mp4 directly. Above 1080p, or with a very high bit rate, they stutter."""
    return not (video.suffix.lower() == ".mp4" and picture["codec_name"] == "h264"
                and picture.get("pix_fmt") in ("yuv420p", "yuvj420p") and min(picture["width"], picture["height"]) <= 1080
                and rate < 40e6 and (not sound or sound["codec_name"] in ("aac", "mp3")))


def fingerprint(video, step):
    """By content: a new export with the same file name is a new version too."""
    h = hashlib.sha256()
    with open(video, "rb") as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
            step(say("a_check"))
    return h.hexdigest()[:16]


def ffmpeg(args, seconds, step, stage):
    """Runs while following the time, and stops at once when canceled. Returns the exit code and what it logged."""
    with tempfile.TemporaryFile() as log:
        run = subprocess.Popen([tool("ffmpeg"), "-y", "-hide_banner", "-nostdin", "-nostats", "-progress", "pipe:1", *args],
                               stdout=subprocess.PIPE, stderr=log, text=True, **library.QUIET)
        try:
            for line in run.stdout:
                if m := re.match(r"out_time_us=(\d+)", line):
                    step(stage, int(m[1]) / 1e4 / seconds)
            code = run.wait()
        finally:
            if run.poll() is None:
                run.kill()
                run.wait()
            run.stdout.close()
        log.seek(0)
        return code, log.read().decode("utf-8", "replace")


def light_copy(video, target, seconds, step):
    if shutil.disk_usage(target.parent).free < 2e9 + seconds * 1e6:
        raise ValueError(say("a_space"))
    scale = "scale='if(gt(iw,ih),-2,min(720,iw))':'if(gt(iw,ih),min(720,ih),-2)',format=yuv420p"
    for codec in (["h264_nvenc", "-preset", "p4", "-cq", "24"], ["libx264", "-preset", "veryfast", "-crf", "23"]):
        code, _ = ffmpeg(["-i", str(video), "-map", "0:V:0", "-map", "0:a:0?", "-vf", scale, "-c:v", *codec, "-g", "48",
                          "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-movflags", "+faststart", str(target)],
                         seconds, step, say("a_copy"))
        if code == 0:
            return
    raise ValueError(say("a_copy_failed"))


def whole(proxy, seconds):
    """Is the copy there, and does it open up to the end?"""
    if not proxy.is_file():
        return False
    try:
        if inspect(proxy)[2] < seconds - 1:
            return False
    except ValueError:
        return False
    return library.grab(proxy, max(0, seconds - 1)) is not None


def whole_copy(video, folder, version, seconds, step):
    """The copy only gets its final name when it is complete: one that a version already uses is never written again."""
    proxy = folder / f"proxy-{version}.mp4"
    if not whole(proxy, seconds):
        part = folder / f"making-{uuid.uuid4().hex}.mp4"
        try:
            light_copy(video, part, seconds, step)
            part.replace(proxy)
        finally:
            part.unlink(missing_ok=True)
    return proxy


# ---- The blocks

def title_of(text):
    s = ""
    for word in text.split()[:7]:
        if s and len(s) + len(word) > 38:
            break
        s += " " + word
    s = re.sub(rf"(?:[\s.,;:!?…-]+(?:{SMALL_WORDS}))*[\s.,;:!?…-]*$", "", s.strip(), flags=re.I)
    return s[:1].upper() + s[1:40] if s else say("b_speech")


def block_length(seconds):
    return max(8, seconds / 25)    # about 25 blocks in a long video, 8 s blocks in a short one


def blocks_from_speech(spoken, seconds):
    goal, blocks, end = block_length(seconds), [], 0
    for start, until, text in spoken:
        if start >= seconds - 0.5:
            break
        gap = start - end
        if gap > goal:
            blocks.append(dict(start=end, title=say("b_quiet" if blocks else "b_opening"), speech=""))
        since = start - blocks[-1]["start"] if blocks else 0
        if not blocks or gap > goal or since >= goal or gap >= 2 and since >= goal / 2:
            blocks.append(dict(start=start if blocks else 0, title=title_of(text), speech=""))
        blocks[-1]["speech"] = (blocks[-1]["speech"] + " " + text).strip()
        end = max(end, min(until, seconds))
    if seconds - end > goal:
        blocks.append(dict(start=end, title=say("b_ending"), speech=""))
    return blocks


def blocks_from_scenes(video, seconds, step):
    code, log = ffmpeg(["-i", str(video), "-an", "-vf", "scale=320:-2,select='gt(scene,0.3)',showinfo", "-f", "null", "-"],
                       seconds, step, say("a_scenes"))
    goal, starts, name = block_length(seconds), [0.0], "b_scene"
    for t in map(float, re.findall(r"pts_time:([\d.]+)", log) if code == 0 else []):
        if t - starts[-1] >= goal and seconds - t >= 1:
            starts.append(t)
    if len(starts) == 1:
        name, starts = "b_part", [i * goal for i in range(max(1, int(seconds // goal)))]
    return [dict(start=t, title=say(name, i), speech="") for i, t in enumerate(starts, 1)]


def tidy(blocks, seconds):
    """Growing times and no repeated titles: the title is how a comment finds its block in another version."""
    out, seen = [], {}
    for b in sorted(blocks, key=lambda b: float(b["start"])):
        start = round(float(b["start"]), 2)
        if out and start - out[-1]["start"] < 0.5 or out and seconds - start < 0.5:
            continue
        title, speech = safety.plain(b.get("title") or say("b_part", len(out) + 1), 200), safety.plain(b.get("speech") or "")
        n = seen[title] = seen.get(title, 0) + 1
        out.append(dict(start=start, title=title + (f" ({n})" if n > 1 else ""), idea=safety.plain(b.get("idea") or "", 500),
                        speech=speech if len(speech) <= 220 else speech[:220].rsplit(" ", 1)[0] + "…"))
    out[0]["start"] = 0
    for i, b in enumerate(out):
        b.update(n=i, end=out[i + 1]["start"] if i + 1 < len(out) else round(seconds, 2))
    return out


def listen(video, seconds, step):
    step(say("a_listen"), 0)
    spoken = []
    for s in review.segments(video):
        # Music or noise read as speech.
        if s.text.strip() and not (s.no_speech_prob > 0.6 and s.avg_logprob < -1):
            spoken.append((s.start, s.end, s.text.strip()))
        step(say("a_listen"), s.end / seconds * 100)
    return spoken


def blocks_of(video, playable, sound, seconds, step):
    """(blocks, a message for the person when they do not come from the speech)"""
    message = say("a_no_speech")
    if sound and seconds >= LONG:
        message = say("a_too_long")
    elif sound and not review.has_whisper():
        message = say("a_no_voice")
    elif sound and (spoken := listen(video, seconds, step)):
        return blocks_from_speech(spoken, seconds), ""
    return blocks_from_scenes(playable, seconds, step), message


# ---- Adding

def source(video):
    video = Path(video)
    if safety.network_path(str(video)) or not video.is_file():
        raise ValueError(say("a_local"))
    video = video.resolve()
    if safety.network_path(str(video)):    # a mapped drive letter can lead to another machine
        raise ValueError(say("a_local"))
    return video


def new_folder(title):
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:50].strip("-") or "video"
    n = 1
    while True:
        folder = library.home() / (base if n == 1 else f"{base}-{n}")
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            n += 1


def prepare(folder, video, title, version, step, blocks=None):
    """Everything timeline.json holds. Returns it and a message."""
    picture, sound, seconds, rate = inspect(video)
    proxy, message = None, ""
    if needs_copy(video, picture, sound, rate):
        proxy = whole_copy(video, folder, version, seconds, step)
    if blocks is None:
        blocks, message = blocks_of(video, proxy or video, sound, seconds, step)
    return dict(title=title, file=str(video), proxy=str(proxy) if proxy else None, version=version,
                created=library.now(), duration=round(seconds, 2), fps=picture["r_frame_rate"],
                blocks=tidy(blocks, seconds)), message


def add(video, title, step, blocks=None):
    """Returns the id and a message. A video that is already there is not added again."""
    video, title = source(video), safety.plain(title, 80)
    if not title:
        raise ValueError(say("s_title"))
    inspect(video)
    version = fingerprint(video, step)
    if there := already(version):
        return there, say("a_there")
    folder = new_folder(title)
    done = False
    try:
        tl, message = prepare(folder, video, title, version, step, blocks)
        with store.locked(library.home() / "adding", wait=10):
            if there := already(version):    # another window added the same video meanwhile
                return there, say("a_there")
            step(say("a_check"))    # last chance to cancel: the wait above can be long
            library.install(folder, tl)
        done = True
        return folder.name, message
    finally:
        if not done:
            undo(folder, version)


def already(version):
    for d in library.every():
        tl = library.timeline(d)
        if version in (tl["version"], (library.candidate(d, tl) or {}).get("version")):
            return d.name
    return None


def undo(folder, version):
    """Take back a folder that did not become a video. Only the files made here: anything else in it belongs to someone."""
    try:
        for name in (f"proxy-{version}.mp4", "timeline.json.lock"):
            (folder / name).unlink(missing_ok=True)
        folder.rmdir()    # refuses when something else is inside
    except OSError:
        pass


def new_version(folder, video, step, blocks=None):
    """A new export of a video that is already there. The person accepts or rejects it on the page."""
    video, tl = source(video), library.timeline(folder)
    version = fingerprint(video, step)
    if version == tl["version"]:
        raise ValueError(say("s_same"))
    if video in {Path(f).resolve() for f in (tl["file"], tl.get("proxy")) if f}:
        raise ValueError(say("s_same_file", video.name))
    new, message = prepare(folder, video, tl["title"], version, step, blocks)
    step(say("a_check"))
    library.install(folder, new)
    return message


def read_blocks(file):
    """An agent can send its own blocks: [{"start": 0, "title": "...", "idea": "...", "speech": "..."}]"""
    blocks = library.load(file)
    if isinstance(blocks, dict):
        blocks = blocks.get("blocks")
    if not isinstance(blocks, list) or not blocks or not all(
            isinstance(b, dict) and store.finite(b.get("start")) and b["start"] >= 0 for b in blocks):
        raise ValueError('Blocks: [{"start": 0, "title": "..."}]')
    return blocks


def ask_file():
    """The system's file window. Runs in a process of its own (`grin timeline choose`): Tk needs the main thread."""
    import tkinter
    from tkinter import filedialog
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return filedialog.askopenfilename(parent=root, title=say("a_window"),
                                          filetypes=[("Video", TYPES), ("*", "*.*")]) or ""
    finally:
        root.destroy()
