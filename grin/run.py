"""grin run -- <command>: run a command, pass its output through and show its progress."""
from contextlib import contextmanager, suppress
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from grin import progress, safety
from grin.i18n import t

PERCENT = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s?%")
FRACTION = re.compile(r"(?<![\d/.])(\d{1,7})\s?/\s?(\d{1,7})(?![\d/])")
CLOCK = re.compile(r"(\d+):(\d\d):(\d\d(?:\.\d+)?)")
BLENDER = re.compile(r"\bFra:(\d+)")


def seconds(text):
    m = CLOCK.search(text)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


class Reader:
    """Finds a percentage in output lines: ffmpeg, Blender, '42%' or '31/120'."""

    def __init__(self, command):
        from grin.adapters.aftereffects import Render
        program = Path(command[0]).stem.lower()
        self.ffmpeg = program == "ffmpeg"
        self.aerender = Render() if program == "aerender" else None
        self.total = None
        self.frames = None
        if Path(command[0]).stem.lower().startswith("blender"):
            try:
                self.frames = int(command[command.index("-s") + 1]), int(command[command.index("-e") + 1])
            except (ValueError, IndexError):
                pass
        if self.ffmpeg and "-t" in command[:-1]:
            value = command[len(command) - 1 - command[::-1].index("-t") + 1]
            try:
                self.total = seconds(value) or float(value)
            except ValueError:
                pass
        self.fixed = self.total is not None

    def read(self, line):
        if self.aerender:
            return self.aerender.read(line)
        if self.ffmpeg:
            if "Duration:" in line and not self.fixed:
                self.total = max(self.total or 0, seconds(line) or 0) or None
            if "time=" in line and self.total:
                now = seconds(line.split("time=", 1)[1])
                return None if now is None else min(99.9, 100 * now / self.total)
            return None
        m = BLENDER.search(line)
        if m and self.frames and self.frames[1] > self.frames[0]:
            a, b = self.frames
            return min(99.9, max(0, 100 * (int(m[1]) - a) / (b - a + 1)))
        found = PERCENT.findall(line)
        if found and float(found[-1]) <= 100:
            return float(found[-1])
        found = FRACTION.findall(line)
        if found and 0 < int(found[-1][1]) and int(found[-1][0]) <= int(found[-1][1]):
            return 100 * int(found[-1][0]) / int(found[-1][1])
        return None


@contextmanager
def child(command, **kwargs):
    """Reap the process even if reading, parsing or reporting fails."""
    with subprocess.Popen(command, stdout=subprocess.PIPE, **kwargs) as process:
        try:
            yield process
        except BaseException:
            with suppress(OSError):
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise


def echo(out, chunk):
    if out is not None:
        try:
            out.write(chunk)
            out.flush()
        except OSError:
            return None  # Downstream reader closed. Keep draining the child.
    return out


def run(command, name=None, id=None):
    if Path(command[0]).stem.casefold() == "handbrakecli":
        from grin.adapters.handbrake import convert
        return convert(command, name, id)
    program = safety.find_program(command[0])
    if not program:
        print(f"grin: command not found: {command[0]}", file=sys.stderr)
        return 127
    id = id or f"run-{os.getpid()}"
    name = name or Path(command[0]).stem
    reader, last, sent, tail = Reader(command), None, 0, ""

    def publish(state="running", step=""):
        with suppress(OSError):
            progress.mark(id, name, 100 if state == "ok" else last, step, state, source="run")

    publish()
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    out = getattr(sys.stdout, "buffer", None)
    buffer = b""
    try:
        with child([program, *command[1:]], stderr=subprocess.STDOUT, env=env) as process:
            while chunk := process.stdout.read1(4096):
                out = echo(out, chunk)
                *lines, buffer = re.split(rb"[\r\n]+", buffer + chunk)
                buffer = buffer[-4096:]
                for raw in lines:
                    line = raw.decode("utf-8", "replace").strip()
                    tail = line or tail
                    value = reader.read(line)
                    last = value if value is not None else last
                if time.time() - sent > 1:
                    sent = time.time()
                    publish()
            code = process.wait()
    except KeyboardInterrupt:
        publish("error", t("cancelled"))
        return 130
    except BaseException:
        publish("error", t("failed"))
        raise
    if code:
        publish("error", f"exit code {code}: {tail}")
    else:
        publish("ok")
    return code
