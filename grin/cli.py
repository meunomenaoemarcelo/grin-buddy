"""The grin command. Without arguments it opens the frog."""
import argparse
import json
import sys

from grin import __version__


def parser():
    from grin import i18n
    from grin.adapters import REGISTRY
    p = argparse.ArgumentParser(prog="grin", description="The desktop frog that helps video editors and their AI agents.")
    p.add_argument("--version", action="version", version=__version__)
    s = p.add_subparsers(dest="command", metavar="command")
    s.add_parser("open", help="open the frog (the default)")
    c = s.add_parser("apps", help=i18n.t("apps_help"))
    c = c.add_mutually_exclusive_group()
    c.add_argument("--catalog", action="store_true", help=i18n.t("catalog"))
    c.add_argument("--watch", nargs=2, metavar=("ID", "PATH"), help=i18n.t("watch_app"))
    c.add_argument("--unwatch", choices=REGISTRY, metavar="ID", help=i18n.t("stop_app"))
    c.add_argument("--notes", choices=REGISTRY, metavar="ID", help=i18n.t("notes_app"))
    c.add_argument("--obs", action="store_true", help=i18n.t("obs_path"))
    c.add_argument("--blender", action="store_true", help=i18n.t("blender_path"))
    c = s.add_parser("run", help="run a command and show its progress: grin run -- ffmpeg -i in.mov out.mp4")
    c.add_argument("--name")
    c.add_argument("argv", nargs=argparse.REMAINDER)
    c = s.add_parser("mark", help="show or update a job")
    c.add_argument("id")
    c.add_argument("name")
    c.add_argument("pct", nargs="?", type=float)
    c.add_argument("--step", default="")
    c.add_argument("--state", choices=("running", "ok", "error"), default="running")
    c = s.add_parser("ask", help="ask the person a question and print the answer")
    c.add_argument("question")
    c.add_argument("--options", nargs="+", default=["yes", "no"])
    c.add_argument("--detail", default="")
    c.add_argument("--wait", type=float, default=300, help="seconds to wait (default 300)")
    c = s.add_parser("state", help="jobs, project and last review, for people and agents")
    c.add_argument("--json", action="store_true")
    c = s.add_parser("notes", help="the notes of your last review")
    c.add_argument("--json", action="store_true")
    c = s.add_parser("review", help="review a video in the browser")
    c.add_argument("video")
    c = s.add_parser("preflight", help=i18n.t("pf_cli_help"), description=i18n.t("pf_cli_help"))
    c.add_argument("video", metavar="VIDEO", help=i18n.t("pf_cli_video"))
    c.add_argument("--json", action="store_true", help=i18n.t("pf_cli_json"))
    c = s.add_parser("load", help="insert a project folder, an editing project or a .grin cartridge")
    c.add_argument("path")
    c = s.add_parser("note", help="write on the cartridge")
    c.add_argument("kind", choices=("stopped", "next", "decision"))
    c.add_argument("text")
    s.add_parser("eject", help="remove the cartridge")
    s.add_parser("resolve", help="copy the GRIN scripts into DaVinci Resolve")
    c = s.add_parser("set", help="change a setting, for example: grin set hotkey ctrl+alt+g")
    c.add_argument("key")
    c.add_argument("value")
    s.add_parser("mcp", help="MCP server for AI agents (stdio)")
    return p


def setting(key, value):
    from grin import i18n, store, watch, windows
    default = store.DEFAULTS.get(key)
    if default is None:
        raise ValueError("Settings: " + ", ".join(store.DEFAULTS))
    if isinstance(default, bool):
        if value.lower() not in ("on", "off", "true", "false"):
            raise ValueError("Use on or off")
        value = value.lower() in ("on", "true")
    elif isinstance(default, list):
        value = [v for v in value.split("|") if v]
    if key == "hotkey":
        windows.parse_hotkey(value)
    if key == "export_folders" and not all(map(watch.local_folder, value)):
        raise ValueError(i18n.t("bad_folder"))
    store.configure(**{key: value})


def main(argv=None):
    a = parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if stream and a.command not in ("run", "mcp") and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        return act(a) or 0
    except (ValueError, OSError) as e:
        print(f"grin: {e}", file=sys.stderr)
        return 1


def cmd_apps(a):
    from grin import adapters, apps, i18n, watch
    if a.catalog:
        for key, spec in adapters.REGISTRY.items():
            print(key, spec.name, " ".join(sorted(watch.FILTERS[spec.media])), sep="\t")
    elif a.watch:
        watch.subscribe(*a.watch)
    elif a.unwatch:
        watch.subscribe(a.unwatch)
    elif a.notes:
        print(adapters.export_latest(a.notes))
    elif a.obs or a.blender:
        from pathlib import Path
        print(Path(__file__).with_name("obs_bridge.py" if a.obs else "blender_bridge.py"))
    else:
        print("\n".join(apps.detect()) or i18n.t("apps_empty"))


def cmd_open(a):
    from grin.ui import main as window
    return window()


def cmd_mcp(a):
    from grin.mcp import main as server
    return server()


def cmd_run(a):
    from grin.run import run
    command = a.argv[1:] if a.argv[:1] == ["--"] else a.argv
    if not command:
        raise ValueError("Write the command after --")
    return run(command, a.name)


def cmd_mark(a):
    from grin import progress
    progress.mark(a.id, a.name, a.pct, a.step, a.state)


def cmd_ask(a):
    from grin import asks
    answer = asks.wait(asks.ask(a.question, a.options, a.detail, "terminal"), a.wait)
    if answer is None:
        print("no answer", file=sys.stderr)
        return 2
    print(answer)


def cmd_state(a):
    from grin import state
    print(json.dumps(state.snapshot(), ensure_ascii=False, indent=1) if a.json else state.text())


def cmd_notes(a):
    from pathlib import Path
    from grin import review
    last = review.latest()
    if not last:
        raise ValueError("No review saved yet")
    print(json.dumps(last, ensure_ascii=False, indent=1) if a.json
          else (Path(last["folder"]) / "notes.md").read_text("utf-8"))


def _timestamp(seconds):
    minutes, ms = divmod(round(seconds * 1000), 60000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{ms // 1000:02}.{ms % 1000:03}"


def cmd_preflight(a):
    from pathlib import Path
    from grin import i18n, preflight
    try:
        findings = preflight.scan(Path(a.video).absolute())
    except FileNotFoundError as exc:
        raise ValueError(i18n.t("pf_missing")) from exc
    if a.json:
        print(json.dumps(findings, allow_nan=False))
    elif not findings:
        print(i18n.t("pf_cli_empty"))
    else:
        print(i18n.t("pf_cli_result"))
        labels = {kind: i18n.t("pf_cli_" + kind) for kind in ("black", "silence", "freeze")}
        for hit in findings:
            print(_timestamp(hit["start"]), f"{hit['duration']:.3f} s", labels[hit["kind"]], sep="  ")


def cmd_review(a):
    import time
    from grin import review
    server = review.serve(a.video)
    try:
        print(f"{server.url}\nCtrl+C closes the review.", flush=True)
        # Reading piped stdin on Windows can block native imports in the voice thread.
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()


def cmd_load(a):
    from pathlib import Path
    from grin import cartridge
    path = cartridge.local(str(Path(a.path).absolute()))
    cartridge.insert(cartridge.create(path.resolve()))


def cmd_note(a):
    from grin import cartridge
    cartridge.note(a.kind, a.text)


def cmd_eject(a):
    from grin import cartridge
    cartridge.eject()


def cmd_resolve(a):
    from grin import i18n, resolve_setup, store
    store.folder("progress")
    for file in resolve_setup.install():
        print(file)
    print(i18n.t("resolve_ok"))


def cmd_set(a):
    setting(a.key, a.value)


# One function per command. Each imports what it needs, so "grin mark" stays fast.
COMMANDS = {None: cmd_open, "open": cmd_open, "apps": cmd_apps, "mcp": cmd_mcp, "run": cmd_run, "mark": cmd_mark,
            "ask": cmd_ask, "state": cmd_state, "notes": cmd_notes, "review": cmd_review, "load": cmd_load,
            "note": cmd_note, "eject": cmd_eject, "resolve": cmd_resolve, "set": cmd_set,
            "preflight": cmd_preflight}


def act(a):
    return COMMANDS[a.command](a)
