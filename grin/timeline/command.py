"""grin timeline: the page for the person, and the commands an AI agent uses to deliver versions and answers."""
import time

from grin.i18n import tl as say
from grin.timeline import add, library

ACTIONS = {"open": "[ID]", "list": "", "notes": "ID", "add": "VIDEO [--title TITLE] [--blocks FILE]",
           "version": "ID VIDEO [--blocks FILE]", "answer": 'ID CODE "what changed"', "choose": ""}
COUNTS = {"open": (0, 1), "list": (0, 0), "notes": (1, 1), "add": (1, 1), "version": (2, 2), "answer": (3, 3), "choose": (0, 0)}


def run(action, args, title=None, blocks=None):
    low, high = COUNTS[action]
    if not low <= len(args) <= high:
        raise ValueError(f"grin timeline {action} {ACTIONS[action]}")
    blocks = add.read_blocks(blocks) if blocks else None
    if action == "add":
        return added(args[0], title, blocks)
    if action == "version":
        message = add.new_version(folder_of(args[0]), args[1], printer(), blocks)
        return print(" ".join(filter(None, ("New version: the person accepts or rejects it on the page.", message))))
    {"open": opened, "list": listed, "notes": notes, "answer": answered, "choose": chosen}[action](*args)


def folder_of(name):
    folder = library.find(name)
    if not folder:
        raise ValueError(f"{say('s_missing')}: {name}")
    return folder


def printer():
    last = [None]

    def step(stage, pct=None):
        if stage != last[0]:
            last[0] = stage
            print(stage, flush=True)
    return step


def added(video, title, blocks):
    name, message = add.add(video, title or add.source(video).stem.replace("_", " "), printer(), blocks)
    print(" ".join(filter(None, (name, message))))


def opened(name=""):
    from grin.timeline import server
    if name:
        folder_of(name)
    page = server.serve(name)
    try:
        print(f"{page.page(name)}\nCtrl+C closes the Timeline.", flush=True)
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        page.shutdown()
        page.server_close()


def listed():
    from grin.timeline import server
    for v in server.listing():
        print(v["id"], f"{v['pending']} open", v["title"], *(["(new version waiting)"] if v.get("candidate") else []), sep="\t")


def notes(name):
    from grin.timeline import notes as writer
    folder = folder_of(name)
    with library.locked(folder):
        writer.export(folder, library.timeline(folder), library.comments(folder))
    print((folder / "NOTES.md").read_text("utf-8"))


def answered(name, code, text):
    new = library.answer(folder_of(name), code, text)
    print("Saved in the new version." if new else "Saved.")


def chosen():
    print(add.ask_file())
