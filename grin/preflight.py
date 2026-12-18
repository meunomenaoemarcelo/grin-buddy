"""Local, read-only FFmpeg checks for possible problems in a rendered cut."""
import math
from pathlib import Path
import re
import stat
import subprocess
import threading

from grin import apps, safety
from grin.i18n import t

FORMATS = {".mp4": "mov", ".m4v": "mov", ".mov": "mov", ".mkv": "matroska", ".webm": "matroska"}
TIMEOUT = 30 * 60
MAX_EVENTS = 10000
FILTER = re.compile(r"^\[Parsed_(black|silence|freeze)detect_\d+ @ [^]]+\] (.*)")
FIELD = re.compile(r"(?:black|silence|freeze)_(start|duration):\s*([0-9.eE+-]+)")


def _append(events, kind, start, duration):
    if len(events) >= MAX_EVENTS:
        raise ValueError(t("pf_limit"))
    if start is not None and math.isfinite(start) and math.isfinite(duration) and duration > 0:
        events.append(dict(kind=kind, start=max(0.0, start), duration=duration))


def _parse(stream):
    events, starts, end = [], {}, 0.0
    for raw in iter(lambda: stream.readline(8192), b""):
        line = raw.decode("ascii", errors="replace").strip()
        if line.startswith("out_time_us=") and line[12:].isdigit():
            end = int(line[12:]) / 1e6
        match = FILTER.match(line)
        if not match:
            continue
        kind, message = match.groups()
        for key, value in FIELD.findall(message):
            if key == "start":
                starts[kind] = float(value)
            else:
                _append(events, kind, starts.pop(kind, None), float(value))
    # freezedetect emits no duration if the picture stays frozen up to EOF.
    if "freeze" in starts:
        _append(events, "freeze", starts["freeze"], end - starts["freeze"])
    return sorted(events, key=lambda event: event["start"])


def _run(command):
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
        expired = threading.Event()

        def stop():
            expired.set()
            process.kill()

        timer = threading.Timer(TIMEOUT, stop)
        timer.daemon = True
        timer.start()
        try:
            events = _parse(process.stderr)
            result = process.wait()
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
        if expired.is_set():
            raise OSError(t("pf_timeout"))
        if result:
            raise OSError(t("pf_failed"))
        return events


def scan(video: Path) -> list[dict]:
    """Scan the first video and optional first audio track. Call from a worker thread."""
    if safety.network_path(str(video)) or not safety.no_controls(str(video)):
        raise ValueError(t("pf_input"))
    path = Path(video)
    demuxer = FORMATS.get(path.suffix.lower())
    info = apps.local_info(path)
    if not demuxer or not info or not stat.S_ISREG(info.st_mode):
        raise ValueError(t("pf_input"))
    program = safety.find_program("ffmpeg")
    if not program:
        raise OSError(t("pf_missing"))
    # Force the container so a renamed playlist cannot open more files or URLs.
    return _run([program, "-hide_banner", "-nostdin", "-nostats", "-loglevel", "info", "-xerror",
                 "-progress", "pipe:2", "-protocol_whitelist", "file", "-f", demuxer, "-i", str(path),
                 "-map", "0:v:0", "-map", "0:a:0?", "-vf", "blackdetect=d=0.25,freezedetect=n=-60dB:d=1",
                 "-af", "silencedetect=n=-50dB:d=1", "-f", "null", "-"])
