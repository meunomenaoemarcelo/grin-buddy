"""Interpret only HandBrakeCLI's JSON progress stream for an explicit conversion."""
from contextlib import suppress
import json
import os
from pathlib import Path
import sys

from grin import adapters, progress, safety
from grin.run import child, echo
from grin.i18n import t


class Reader:
    def __init__(self):
        self.pending = ""
        self.done = False
        self.pct = None
        self.step = ""

    def read(self, line):
        if line.startswith("Progress:"):
            self.pending = line.partition(":")[2].strip()
        elif self.pending:
            self.pending += line.strip()
        if len(self.pending) > 16384:
            self.pending = ""
        if not self.pending.endswith("}"):
            return False
        try:
            event = json.loads(self.pending)
        except (ValueError, RecursionError):
            return False
        self.pending = ""
        if not isinstance(event, dict):
            return False
        if event.get("State") == "WORKDONE":
            result = event.get("WorkDone")
            error = result.get("Error") if isinstance(result, dict) else None
            self.done = type(error) is int and error == 0
            return False
        w = event.get("Working")
        if event.get("State") != "WORKING" or not isinstance(w, dict):
            return False
        part, total, fraction = w.get("Pass"), w.get("PassCount"), w.get("Progress")
        if not (type(part) is type(total) is int and 1 <= part <= total <= 1000
                and type(fraction) in (float, int) and 0 <= fraction <= 1):
            return False
        self.done = False
        self.pct = min(99, 100 * (part - 1 + fraction) / total)
        self.step = t("hb_pass", part, total)
        return True


def output_path(args):
    outputs = []
    for i, arg in enumerate(args):
        if arg in ("-o", "--output"):
            outputs.append(args[i + 1] if i + 1 < len(args) else "")
        elif arg.startswith("--output="):
            outputs.append(arg.partition("=")[2])
        elif arg.startswith("-o") or arg == "--":
            raise ValueError(t("hb_output"))
    if len(outputs) != 1 or not outputs[0] or os.path.lexists(outputs[0]):
        raise ValueError(t("hb_output"))
    return Path(outputs[0])


def completed(output):
    try:
        return output.is_file() and output.stat().st_size > 0
    except OSError:
        return False


def encoder(name):
    if "handbrake" not in adapters.choices():
        raise ValueError(t("hb_enable"))
    program = safety.find_program(name)
    if not program:
        raise ValueError(t("no_cli"))
    return program


def convert(command, name=None, id=None):
    program = encoder(command[0])
    args = command[1:]
    output = output_path(args)
    job = id or "handbrake-" + progress.output_key(output)
    name = name or "HandBrakeCLI"
    reader = Reader()
    active = True

    def publish(state="running", step=""):
        nonlocal active
        active = active and "handbrake" in adapters.choices()
        if active:
            with suppress(OSError):
                progress.mark(job, name, 100 if state == "ok" else reader.pct, step, state, source="handbrake")

    if "--json" not in args:
        args.append("--json")
    out = getattr(sys.stdout, "buffer", None)
    try:
        with child([program, *args]) as process:
            publish()
            for line in process.stdout:
                out = echo(out, line)
                if active and reader.read(line.decode("utf-8", "replace").strip()):
                    publish(step=reader.step)
            code = process.wait()
    except KeyboardInterrupt:
        publish("error", t("cancelled"))
        return 130
    except BaseException:
        publish("error", t("hb_failed"))
        raise
    if code or not reader.done or not completed(output):
        publish("error", t("hb_failed"))
        return code or 1
    publish("ok")
    return 0
