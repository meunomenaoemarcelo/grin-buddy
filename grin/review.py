"""Review mode: watch a cut in the browser, talk or type, get timed notes. Everything stays on this computer."""
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser

from grin import history, i18n, markers, safety, store

WEB = Path(__file__).resolve().parent / "web"
PAGES = {"/live.js": ("live.js", "text/javascript"), "/capture.js": ("capture.js", "text/javascript"),
         "/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
TYPES = {".mp4", ".m4v", ".mov", ".webm", ".mkv"}
HIDDEN = dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
LIMIT = 16 * 1024 * 1024


def has_whisper():
    from importlib.util import find_spec
    return find_spec("faster_whisper") is not None


def probe(video):
    """fps, size and duration from ffprobe, or {} when it is not installed."""
    program = safety.find_program("ffprobe")
    if not program:
        return {}
    try:
        out = subprocess.run([program, "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=avg_frame_rate,width,height:format=duration", "-of", "json", str(video)],
                             capture_output=True, timeout=20, **HIDDEN).stdout
        d = json.loads(out)
        s = d["streams"][0]
        a, b = map(int, s["avg_frame_rate"].split("/"))
        return dict(fps=round(a / b, 3), width=s["width"], height=s["height"], duration=float(d["format"]["duration"]))
    except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError, subprocess.SubprocessError):
        return {}


def video_time(track, at):
    """Where the video was at a moment of the recording.

    track: [ms of the recording, seconds of the video, speed (0 = paused)], in order."""
    before = None
    for i, (ms, _, _) in enumerate(track):
        if ms > at:
            break
        before = i
    if before is None:
        return track[0][1] if track else 0.0
    ms, position, speed = track[before]
    end = track[before + 1][0] if before + 1 < len(track) else math.inf
    return max(0.0, position + (min(at, end) - ms) / 1000 * speed)


def number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError("Number out of range")
    return value


def decode(audio):
    """16 kHz mono samples. Done here because faster-whisper 1.2 does not open files with the newest PyAV."""
    import av
    import numpy as np
    parts = []
    with av.open(str(audio) if isinstance(audio, Path) else audio, format="webm") as container:
        to = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in container.decode(audio=0):
            parts += [f.to_ndarray().reshape(-1) for f in to.resample(frame)]
        parts += [f.to_ndarray().reshape(-1) for f in to.resample(None)]
    return (np.concatenate(parts) if parts else np.zeros(0, np.int16)).astype(np.float32) / 32768


def sentences(words):
    """One note per thought: a long pause, or a full stop and a short pause, starts another."""
    start, text, end = None, "", 0
    for w in words:
        gap = w.start - end
        if text and (gap > 1.2 or gap > 0.35 and text.rstrip()[-1:] in ".?!…。？！"):
            yield start, text.strip()
            text = ""
        if not text.strip():
            start, text = w.start, ""
        text, end = text + w.word, w.end
    if text.strip():
        yield start, text.strip()


def load_model():
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    from faster_whisper import WhisperModel
    c = store.config()
    how = dict(device=c["whisper_device"], compute_type="int8" if c["whisper_device"] == "cpu" else "default")
    try:    # with the model already here, nothing goes to the network
        model = WhisperModel(c["whisper_model"], local_files_only=True, **how)
    except (OSError, ValueError, RuntimeError):
        model = WhisperModel(c["whisper_model"], **how)
    return model


def transcribe(audio, model=None):
    """Yields (seconds into the recording, sentence). The model downloads once."""
    samples = decode(audio)
    if samples.size < 1600:
        return
    model = model or load_model()
    c = store.config()
    segments, _ = model.transcribe(samples, language=c["whisper_language"] or None, vad_filter=True,
                                   vad_parameters=dict(min_silence_duration_ms=700),
                                   condition_on_previous_text=False, word_timestamps=True)
    yield from sentences(w for s in segments for w in s.words or [])


def _note(data, typed=False):
    start = number(data["t"], 0, 1e6)
    note = dict(t=start, text=markers.clean(data["text"])[:1000],
                by="typed" if typed or data.get("by") != "voice" else "voice")
    if "end" in data:
        note["end"] = number(data["end"], start, 1e6)
    if "drawing" in data:
        shape = data["drawing"]
        kind, points = shape["kind"], shape["points"]
        low, high = {"point": (1, 1), "region": (2, 2), "pen": (1, 512)}[kind]
        if not isinstance(points, list) or not low <= len(points) <= high:
            raise ValueError("Invalid drawing")
        note["drawing"] = dict(kind=kind, at=number(shape.get("at", start), 0, 1e6),
                               points=[[round(number(x, 0, 1), 5), round(number(y, 0, 1), 5)]
                                                  for x, y in points])
    return note


class Review:
    """One recording. States: ready, recording, transcribing, edit, saving, saved."""

    def __init__(self, video):
        self.video = Path(video).resolve()
        if not self.video.is_file() or self.video.suffix.lower() not in TYPES:
            raise ValueError("Choose a video the browser can play: mp4, mov (H.264) or webm")
        self.project = history.scope()
        if self.project == "":
            raise ValueError(i18n.t("config_read_failed"))
        info = self.video.stat()
        identity = (self.project, str(self.video), info.st_size, info.st_mtime_ns)
        digest = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        self.position = store.home() / "positions" / (digest + ".json")
        self.info = probe(self.video)
        self.state, self.error, self.folder = "ready", "", None
        self.notes, self.files = [], []
        self.lock = threading.RLock()

    def bookmark(self, body):
        position = number(body["t"], 0, 1e6)
        store.write(self.position, dict(t=position))

    def describe(self):
        with self.lock:
            return dict(state=self.state, error=self.error, video=self.video.name, info=self.info, notes=self.notes,
                        folder=str(self.folder or ""), files=self.files, whisper=has_whisper(),
                        resume=store.read(self.position).get("t", 0))

    def start(self):
        with self.lock:
            if self.state in ("saving", "closed"):
                raise ValueError(i18n.t("busy"))
            if self.state in ("recording", "transcribing"):
                raise ValueError("Already recording")
            self.folder = store.folder("reviews") / (datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3))
            self.folder.mkdir()
            self.preview = None
            self.notes, self.files, self.state, self.error = [], [], "recording", ""

    def audio(self, data):
        with self.lock:
            if self.state != "recording":
                raise ValueError("Not recording")
            with open(self.folder / "voice.webm", "ab") as f:
                f.write(data)

    def stop(self, d):
        track = [[number(a, 0, 1e9), number(b, 0, 1e6), number(c, 0, 16)] for a, b, c in d["track"][:200000]]
        typed = [_note(n, typed=True) for n in d["typed"][:5000]]
        with self.lock:
            if self.state != "recording":
                raise ValueError("Not recording")
            for key, low, high in (("fps", 1, 240), ("width", 1, 20000), ("height", 1, 20000), ("duration", 0, 1e6)):
                if self.info.get(key) is None and d.get(key) is not None:
                    self.info[key] = number(d[key], low, high)
            self.notes = [n for n in typed if n["text"]]
            voice = self.folder / "voice.webm"
            talk = voice.is_file() and voice.stat().st_size > 0
            store.write(self.folder / "session.json", dict(video=str(self.video), track=track, typed=typed))
            if self.preview is not None:
                from grin import live
                live.finish(self)
            if talk and has_whisper():
                # listen takes this lock before publishing any results.
                threading.Thread(target=self.listen, args=(voice, track), daemon=True).start()
                self.state = "transcribing"
            else:
                self.state = "edit"
                self.error = "no-whisper" if talk else ""

    def listen(self, voice, track):
        error = ""
        try:
            for at, text in transcribe(voice):
                with self.lock:
                    self.notes.append(dict(t=round(video_time(track, at * 1000), 3), text=text, by="voice"))
        except Exception as e:     # any model, driver or download problem: the voice file is safe
            logging.exception("transcription")
            error = f"{type(e).__name__}: {e}"[:300]
        with self.lock:
            self.notes.sort(key=lambda n: n["t"])
            self.state, self.error = "edit", error

    def save(self, d):
        fps = float(number(d["fps"], 1, 240))
        markers.start_frames(d["start"], fps)
        notes = [_note(n) for n in d["notes"][:5000]]
        notes = sorted((n for n in notes if n["text"]), key=lambda n: n["t"])
        with self.lock:
            if self.state == "saving":
                raise ValueError(i18n.t("busy"))
            if self.state not in ("edit", "saved"):
                raise ValueError("Nothing to save yet")
            previous, self.state = self.state, "saving"
        try:
            self.pictures(notes)
            review = dict(project_id=self.project, video=str(self.video), video_name=self.video.name,
                          fps=fps, start=d["start"].strip(),
                          width=self.info.get("width"), height=self.info.get("height"),
                          duration=self.info.get("duration") or max([n["t"] for n in notes], default=0) + 1,
                          created=datetime.now().astimezone().isoformat(timespec="seconds"), notes=notes)
            files = markers.export(self.folder, review)
            history.remember(self.project, self.folder)
        except Exception:
            with self.lock:
                self.state = previous
            raise
        with self.lock:
            self.files, self.notes, self.state, self.error = files, notes, "saved", ""

    def pictures(self, notes):
        """One small frame per note, so an agent can see what you were talking about. Needs ffmpeg."""
        program = safety.find_program("ffmpeg")
        if not program:
            return
        (self.folder / "frames").mkdir(exist_ok=True)
        deadline = time.monotonic() + 60
        for i, n in enumerate(notes[:200], 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            name = f"frames/{i:03}.jpg"
            try:
                subprocess.run([program, "-v", "error", "-nostdin", "-y", "-ss", f"{n.get('drawing', {}).get('at', n['t']):.3f}", "-i",
                                str(self.video), "-frames:v", "1", "-vf", "scale=960:-2", str(self.folder / name)],
                               timeout=min(30, remaining), capture_output=True, **HIDDEN)
            except (OSError, subprocess.SubprocessError):
                return
            if (self.folder / name).is_file():
                n["frame"] = name


def latest():
    """Latest review of the current cartridge, or standalone review when ejected."""
    return history.latest_for(history.scope())


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 10

    def log_message(self, *_):
        pass

    def head(self, code, kind, length, **extra):
        self.send_response(code)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'none'")
        for name, value in extra.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()

    def reply(self, code=200, **info):
        body = json.dumps(info).encode()
        self.head(code, "application/json", len(body))
        self.wfile.write(body)

    def allowed(self, query):
        """Only the page GRIN opened, with its secret key, can talk to the server."""
        host = f"127.0.0.1:{self.server.server_port}"
        key = self.headers.get("X-Grin-Key") or query.get("key", [""])[0]
        return (self.headers.get("Host") == host and self.headers.get("Origin") in (None, "http://" + host)
                and self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin")
                and secrets.compare_digest(key.encode(), self.server.key.encode()))

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path in PAGES:    # static files hold nothing private
            name, kind = PAGES[url.path]
            body = (WEB / name).read_bytes()
            self.head(200, kind + "; charset=utf-8", len(body))
            return self.wfile.write(body)
        if not self.allowed(urllib.parse.parse_qs(url.query)):
            self.close_connection = True
            return self.reply(403, error="Open the review from GRIN")
        if url.path == "/status":
            return self.reply(**self.server.review.describe())
        if url.path == "/text":
            return self.reply(**i18n.web())
        if url.path == "/video":
            return self.send_video(self.server.review.video)
        self.reply(404, error="Not found")

    def send_video(self, file):
        size = file.stat().st_size
        a, b, code = 0, size - 1, 200
        # Browsers refuse video/quicktime, yet play H.264 inside a .mov when it is called mp4.
        kind = "video/webm" if file.suffix.lower() in (".webm", ".mkv") else "video/mp4"
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and (m[1] or m[2]):
            if m[1]:
                a, b = int(m[1]), min(int(m[2] or size - 1), size - 1)
            else:
                a = max(0, size - int(m[2]))
            code = 206
            if a > b:
                return self.head(416, kind, 0, Content_Range=f"bytes */{size}")
        extra = dict(Content_Range=f"bytes {a}-{b}/{size}") if code == 206 else {}
        self.head(code, kind, b - a + 1, Accept_Ranges="bytes", **extra)
        try:
            with open(file, "rb") as f:
                f.seek(a)
                left = b - a + 1
                while left > 0 and (chunk := f.read(min(left, 1 << 18))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except OSError:    # the browser gave up on this range
            self.close_connection = True

    def refuse(self):
        self.close_connection = True
        self.reply(403, error="Open the review from GRIN")
        # Windows can reset the connection before the client sees the 403
        # if the POST body is still arriving. Discard only small bodies.
        length = self.headers.get("Content-Length", "")
        if re.fullmatch(r"[0-9]{1,4}", length):
            self.connection.settimeout(0.2)
            try:
                self.rfile.read(int(length))
            except OSError:
                pass

    def do_POST(self):
        if not self.allowed({}):
            return self.refuse()
        try:
            length = int(self.headers.get("Content-Length", "-1"))
            if not 0 <= length <= LIMIT:
                self.close_connection = True
                return self.reply(413, error="Too large")
            data, review = self.rfile.read(length), self.server.review
            if self.path == "/live":
                from grin import live
                return self.reply(**live.preview(review, data))
            if self.path == "/position":
                review.bookmark(json.loads(data))
                return self.reply()
            action = {"/start": lambda: review.start(), "/audio": lambda: review.audio(data),
                      "/stop": lambda: review.stop(json.loads(data)),
                      "/save": lambda: review.save(json.loads(data))}.get(self.path)
            if action is None:
                return self.reply(404, error="Not found")
            action()
            self.reply(**review.describe())
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError) as e:
            self.reply(400, error=str(e))
        except OSError as e:
            self.reply(507, error=str(e))


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(*args, **kwargs)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):   # a closed tab is not an error
            super().handle_error(request, address)


def serve(video, open_browser=True):
    """Start the review in a background thread. Returns the server; server.url is the page."""
    review = Review(video)
    server = Server(("127.0.0.1", 0), Handler)   # a free port every time
    server.review, server.key = review, secrets.token_urlsafe(24)
    server.url = f"http://127.0.0.1:{server.server_port}/#{server.key}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if open_browser:
        webbrowser.open(server.url)
    return server
