"""The Timeline page. Only this computer can reach it, and only with the key GRIN put in the address."""
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import urllib.parse
import uuid
import webbrowser

from grin import review, safety, store
from grin.i18n import timeline_web, tl as say
from grin.timeline import add, cuts, library

WEB = review.WEB / "timeline"
PAGES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/editor.js": ("editor.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
STRIPS = {"strip.jpg": "image/jpeg", "peaks.bin": "application/octet-stream"}
PORT = 47190    # a fixed port keeps unsaved drafts, which the browser stores by address; another one if it is taken
DAMAGED = (KeyError, TypeError, AttributeError, IndexError)


def version_of(folder, wanted):
    tl = library.timeline(folder)
    found = next((x for x in (tl, library.candidate(folder, tl)) if x and x["version"] == wanted), None)
    if not found:
        raise FileNotFoundError(wanted)
    return found


def listing():
    out = []
    for d in library.every():
        try:
            tl, items = library.timeline(d), library.comments(d)
            new = library.candidate(d, tl)
            out.append(dict(id=d.name, title=tl["title"], created=tl["created"], version=tl["version"],
                            candidate=new and new["version"], pending=sum(c["state"] == "open" for c in items)))
        except (ValueError, *DAMAGED):    # one damaged video does not hide the others
            out.append(dict(id=d.name, title=d.name + " (!)", created="", pending=0))
    return sorted(out, key=lambda v: v["created"], reverse=True)


def everything(folder):
    tl = library.timeline(folder)
    new, last = library.candidate(folder, tl), library.undoable(folder, tl)

    def with_cut(x):
        return dict(x, cut=cuts.load(folder, x), step=cuts.step(x))
    return dict(with_cut(tl), id=folder.name, candidate=new and with_cut(new),
                undo=last and dict(action=last["action"], id=last["id"]),
                comments=[c for c in library.with_answers(folder, library.comments(folder), tl) if c["state"] != "deleted"])


class Adding:
    """The Add video button. The page never sends a path: only a key for the file the person chose in the window."""

    def __init__(self):
        self.job, self.chosen, self.window, self.lock = None, {}, threading.Lock(), threading.Lock()

    def status(self):
        return self.job.info if self.job else {}

    def working(self):
        return bool(self.job) and self.job.info["state"] == "working"

    def act(self, data):
        act = {"choose": self.choose, "create": self.create, "cancel": self.cancel, "clear": self.clear}.get(data.get("action"))
        if not act:
            raise ValueError(say("s_request"))
        return act(data) or dict(ok=True)

    def choose(self, _):
        if not self.window.acquire(blocking=False):
            raise ValueError(say("s_choosing"))
        try:
            file = ask()
        finally:
            self.window.release()
        if not file:
            return dict(nothing=True)
        key = uuid.uuid4().hex
        self.chosen = {key: file}
        return dict(key=key, file=Path(file).name, title=re.sub(r"[_\s]+", " ", Path(file).stem).strip())

    def create(self, data):
        with self.lock:
            if self.working():
                raise ValueError(say("s_adding"))
            title = safety.plain(data.get("title") or "", 80)
            if not title:
                raise ValueError(say("s_title"))
            file = self.chosen.pop(data.get("key"), None)
            if not file:
                raise ValueError(say("s_choose_again"))
            self.job = add.Job(Path(file).name)
            threading.Thread(target=self.job.run, args=(file, title), daemon=True).start()

    def cancel(self, _=None):
        if self.working():
            self.job.stop.set()

    def clear(self, _):
        if not self.working():
            self.job = None


def ask():
    """Opens the file window in another process and returns the path."""
    if getattr(sys, "frozen", False):
        command = [sys.executable]
    else:    # pythonw has no output to give the path back
        python = Path(sys.executable)
        console = python.with_name("python.exe")
        command = [str(console if python.name.lower() == "pythonw.exe" and console.is_file() else python), "-m", "grin"]
    run = subprocess.run([*command, "timeline", "choose"], stdin=subprocess.DEVNULL, capture_output=True,
                         cwd=Path(review.__file__).resolve().parents[1], **review.HIDDEN)
    if run.returncode:
        raise ValueError(say("s_no_window"))
    return run.stdout.decode("utf-8").strip()


class Handler(review.Handler):
    def send(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.head(code, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def fail(self, code, text):
        self.send(dict(error=text), code)

    def static(self, path):
        if path == "/words.js":
            body, kind = b"const WORDS = " + json.dumps(timeline_web()).encode() + b";\n", "text/javascript"
        else:
            name, kind = PAGES[path]
            body = (WEB / name).read_bytes()
        self.head(200, kind + "; charset=utf-8", len(body))
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path in PAGES or url.path == "/words.js":    # nothing private here
            return self.static(url.path)
        if not self.allowed(urllib.parse.parse_qs(url.query)):
            self.close_connection = True
            return self.fail(403, say("s_key"))
        try:
            self.route(url.path.strip("/").split("/"))
        except FileNotFoundError:
            self.fail(404, say("s_missing"))
        except ConnectionError:
            self.close_connection = True
        except (OSError, ValueError, *DAMAGED):
            self.fail(500, say("s_broken"))

    def route(self, parts):
        if parts == ["api", "videos"]:
            return self.send(listing())
        if parts == ["api", "add"]:
            return self.send(self.server.adding.status())
        folder = library.find(parts[1 if parts[0] in ("media", "strip") else 2]) if len(parts) > 2 else None
        if folder and parts[:2] == ["api", "video"] and len(parts) == 3:
            return self.send(everything(folder))
        if folder and parts[0] == "media" and len(parts) == 3:
            return self.send_video(library.media(version_of(folder, parts[2])))
        if folder and parts[0] == "strip" and len(parts) == 4 and parts[3] in STRIPS:
            file = cuts.strip(folder, version_of(folder, parts[2]), parts[3])
            if not file:
                return self.send(dict(working=True), 202)
            body = file.read_bytes()
            self.head(200, STRIPS[parts[3]], len(body))
            return self.wfile.write(body)
        self.fail(404, say("s_missing"))

    def do_POST(self):
        if not self.allowed({}):
            return self.refuse()
        parts = urllib.parse.urlsplit(self.path).path.strip("/").split("/")
        try:
            data = self.body(2 << 20 if parts[-1] == "cut" else 1 << 16)
            if parts == ["api", "add"]:
                return self.send(self.server.adding.act(data))
            folder = library.find(parts[2]) if len(parts) == 4 and parts[:2] == ["api", "video"] else None
            act = {"decide": library.decide, "comment": library.comment, "cut": cuts.save}.get(parts[-1])
            if not folder or not act:
                return self.fail(404, say("s_missing"))
            self.send(act(folder, data))
        except library.Conflict as e:
            self.fail(409, str(e))
        except store.Busy:
            self.fail(503, say("s_busy"))
        except OSError as e:
            self.fail(507, say("s_disk", e.strerror or type(e).__name__))
        except (ValueError, OverflowError, RecursionError) as e:
            self.fail(400, str(e))
        except DAMAGED:
            self.fail(400, say("s_request"))

    def body(self, limit):
        length = int(self.headers.get("Content-Length", "-1"))
        if not 0 <= length <= limit:
            self.close_connection = True
            raise ValueError(say("s_request"))
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError(say("s_request"))
        return data


class Server(review.Server):
    allow_reuse_address = sys.platform != "win32"    # on Windows it would let two programs share the port

    def __init__(self, *args):
        self.adding = Adding()    # first: when the port is taken, server_close runs before __init__ ends
        super().__init__(*args)

    def page(self, name=""):
        return self.url + (f"/{name}" if name else "")

    def server_close(self):
        self.adding.cancel()
        super().server_close()


def serve(name="", open_browser=True, port=PORT):
    """Start the Timeline in a background thread. Returns the server; server.url is the page."""
    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        server = Server(("127.0.0.1", 0), Handler)
    server.key = secrets.token_urlsafe(24)
    server.url = f"http://127.0.0.1:{server.server_port}/#{server.key}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=library.missing_frames, daemon=True).start()
    if open_browser:
        webbrowser.open(server.page(name))
    return server
