"""Interpret only HandBrakeCLI's JSON progress stream for an explicit conversion."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from grin import adapters, progress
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


def echo(line):
    """Pass HandBrakeCLI's own output through, untouched."""
    if hasattr(sys.stdout, "buffer"):
        sys.stdout.buffer.write(line)
        sys.stdout.buffer.flush()


def convert(command, name=None, id=None):
    if "handbrake" not in adapters.choices():
        raise ValueError(t("hb_enable"))
    program = shutil.which(command[0])
    if not program:
        raise ValueError(t("no_cli"))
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
            progress.mark(job, name, 100 if state == "ok" else reader.pct, step, state, source="handbrake")

    if "--json" not in args:
        args.append("--json")
    with subprocess.Popen([program, *args], stdout=subprocess.PIPE) as process:
        try:
            publish()
            for line in process.stdout:
                echo(line)
                if active and reader.read(line.decode("utf-8", "replace").strip()):
                    publish(step=reader.step)
            code = process.wait()
        except KeyboardInterrupt:
            process.terminate()
            process.wait()
            publish("error", t("cancelled"))
            return 130
    if code or not reader.done or not output.is_file() or not output.stat().st_size:
        publish("error", t("hb_failed"))
        return code or 1
    publish("ok")
    return 0
