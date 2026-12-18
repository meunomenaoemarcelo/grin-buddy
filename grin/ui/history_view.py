"""Review history in its own window: stills, filters and each note in full.

The frog window redraws every 0.8 s and keeps its quick list. This window never follows that timer.
It loads the notes once, filters them in memory and reloads only after a change or when asked.
It changes one thing: whether a note is done. Reviews, stills and marker files stay as they are.
"""
import base64
import logging
from pathlib import Path
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import font

from grin import cartridge, safety, store
from grin.i18n import t
from grin.ui.notes import Missing, backend, clock, valid
from grin.ui.theme import ACTIVE, BG, FIELD, GREEN, HOVER, LINE, SOFT, TEXT

THUMB, LARGE = (160, 90), (480, 270)
PAGE_SIZE = 40
CACHE = 240
STATUSES = ("open", "done", "all")
THREADED = True      # tests decode stills in the Tk thread
HIDDEN = dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
PNG_LIMIT = 4 * 1024 * 1024


# ---- pure parts: no Tk
def matches(note, status="open", search="", video=""):
    if status == "open" and note["resolved"] or status == "done" and not note["resolved"]:
        return False
    if video and note["video"] != video:
        return False
    words = search.casefold().split()
    haystack = (note["text"] + " " + Path(note["video"]).name).casefold()
    return all(w in haystack for w in words)


def select(notes, status="open", search="", video=""):
    return [n for n in notes if matches(n, status, search, video)]


def videos(notes):
    """(label, path) per video, newest review first. Same file names in different folders get the folder too."""
    paths = list(dict.fromkeys(n["video"] for n in notes))
    names = [Path(p).name for p in paths]
    return [(name if names.count(name) == 1 else f"{name} ({Path(p).parent.name})", p)
            for name, p in zip(names, paths, strict=True)]


def preview(text, limit=160):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def stamp(created):
    """2026-12-18T10:22:03-03:00 becomes 2026-12-18 10:22. Anything else stays empty."""
    if len(created) >= 16 and created[4] == "-" and created[10] == "T":
        return created[:10] + " " + created[11:16]
    return ""


def decode(path, size):
    """A small picture of a local still: a PIL image, PNG bytes or None. Runs outside the Tk thread.

    Tk 8.6 cannot read JPEG. Pillow is used when installed, otherwise ffmpeg (which made the stills)
    converts in memory. Nothing is written to disk."""
    try:
        from PIL import Image
    except ImportError:
        Image = None
    if Image:
        try:
            with Image.open(path) as im:
                im.draft("RGB", size)
                im = im.convert("RGB")
            im.thumbnail(size)
            return im
        except Exception:
            logging.warning("GRIN could not read a still", exc_info=True)
            return None
    program = safety.find_program("ffmpeg")
    if not program:
        return None
    w, h = size
    try:
        out = subprocess.run([program, "-v", "error", "-nostdin", "-i", "file:" + str(path), "-frames:v", "1",
                              "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease",
                              "-f", "image2pipe", "-c:v", "png", "-"],
                             capture_output=True, timeout=10, **HIDDEN)
    except (OSError, subprocess.SubprocessError):
        return None
    data = out.stdout
    return data if out.returncode == 0 and data.startswith(b"\x89PNG") and len(data) < PNG_LIMIT else None


def photo(master, result):
    if result is None:
        return None
    if isinstance(result, bytes):
        return tk.PhotoImage(master=master, data=base64.b64encode(result).decode("ascii"))
    from PIL import ImageTk
    return ImageTk.PhotoImage(result, master=master)


class Thumbs:
    """Stills decoded one at a time in a worker thread, then turned into Tk images in the Tk thread."""

    def __init__(self, master, threaded=True):
        self.master, self.threaded = master, threaded
        self.cache, self.waiting = {}, {}
        self.jobs, self.done = queue.SimpleQueue(), queue.SimpleQueue()
        self.worker = self.poll = None
        self.closed = False

    def get(self, path, size, callback):
        key = (path, size)
        if key in self.cache:
            return callback(self.cache[key])
        if key in self.waiting:
            return self.waiting[key].append(callback)
        self.waiting[key] = [callback]
        if not self.threaded:
            return self.finish(key, decode(path, size))
        self.jobs.put(key)
        if not self.worker:
            self.worker = threading.Thread(target=self.run, daemon=True, name="grin-stills")
            self.worker.start()
        self.schedule()

    def run(self):
        while True:
            key = self.jobs.get()
            if key is None:
                return
            try:
                result = decode(*key)
            except Exception:
                logging.exception("GRIN still")
                result = None
            self.done.put((key, result))

    def schedule(self):
        if self.poll is None and not self.closed:
            self.poll = self.master.after(100, self.pump)

    def pump(self):
        self.poll = None
        while True:
            try:
                key, result = self.done.get_nowait()
            except queue.Empty:
                break
            self.finish(key, result)
        if self.waiting:
            self.schedule()

    def finish(self, key, result):
        if self.closed:
            return
        try:
            image = photo(self.master, result)
        except Exception:
            logging.warning("GRIN could not show a still", exc_info=True)
            image = None
        self.cache[key] = image
        for callback in self.waiting.pop(key, []):
            callback(image)

    def keep(self, keys):
        """Forget pictures nobody shows once there are many. A label keeps its own until redrawn."""
        if len(self.cache) > CACHE:
            self.cache = {k: v for k, v in self.cache.items() if k in keys}

    def close(self):
        self.closed = True
        self.jobs.put(None)
        if self.poll:
            self.master.after_cancel(self.poll)
            self.poll = None


class HistoryView:
    def __init__(self, owner):
        self.owner = owner
        self.notes, self.shown, self.cards = [], [], {}
        self.selected, self.limit, self.undo, self.pending, self.debounce = None, PAGE_SIZE, [], None, None
        top = self.top = tk.Toplevel(owner.root, bg=BG)
        top.title("GRIN  /  " + t("hv_title"))
        top.geometry("1040x660")
        top.minsize(760, 460)
        top.protocol("WM_DELETE_WINDOW", self.close)
        size = owner.visual.get("size", 11) if isinstance(getattr(owner, "visual", None), dict) else 11
        family = font.Font(root=top, name="TkDefaultFont", exists=True).actual("family")
        self.font = font.Font(root=top, family=family, size=size)
        self.bold = font.Font(root=top, family=family, size=size, weight="bold")
        self.big = font.Font(root=top, family=family, size=size + 2)
        self.title_font = font.Font(root=top, family=family, size=size + 4, weight="bold")
        self.thumbs = Thumbs(top, THREADED)
        self.status = tk.StringVar(top, "open")
        self.search = tk.StringVar(top)
        self.video = tk.StringVar(top, "")
        self.video_label = tk.StringVar(top, t("hv_all_videos"))
        self.message = tk.StringVar(top)
        self.count = tk.StringVar(top)
        self.layout()
        self.search.trace_add("write", lambda *_: self.later())
        for key, action in (("<Escape>", self.escape), ("<Control-f>", lambda: self.find.focus_set()),
                            ("<Control-z>", self.do_undo), ("<Up>", lambda: self.step(-1)),
                            ("<Down>", lambda: self.step(1)), ("<Return>", self.enter), ("<F5>", self.reload)):
            top.bind(key, lambda e, a=action: self.key(e, a))
        top.bind("<MouseWheel>", self.wheel)
        top.bind("<Button-4>", lambda e: self.wheel(e, -1))
        top.bind("<Button-5>", lambda e: self.wheel(e, 1))
        self.reload()
        self.raise_()

    # ---- building the window
    def button(self, parent, text, command, primary=False, **extra):
        return tk.Button(parent, text=text, command=command, font=self.bold if primary else self.font,
                         bg=GREEN if primary else FIELD, fg=BG if primary else TEXT, activebackground=ACTIVE,
                         activeforeground=GREEN, relief="flat", padx=10, pady=3, cursor="hand2",
                         highlightthickness=2, highlightcolor=GREEN, highlightbackground=BG, **extra)

    def label(self, parent, text="", color=TEXT, bold=False, **extra):
        extra.setdefault("bg", parent["bg"])
        return tk.Label(parent, text=text, fg=color, font=self.bold if bold else self.font, anchor="w",
                        justify="left", **extra)

    def layout(self):
        top = self.top
        head = tk.Frame(top, bg=BG, padx=14, pady=10)
        head.pack(fill="x")
        tk.Label(head, text=t("hv_title"), bg=BG, fg=GREEN, font=self.title_font).pack(side="left")
        self.label(head, textvariable=self.count, color=SOFT).pack(side="left", padx=14)
        self.button(head, t("hv_close"), self.close).pack(side="right")
        self.button(head, t("hv_reload"), self.reload).pack(side="right", padx=6)

        bar = tk.Frame(top, bg=BG, padx=14)
        bar.pack(fill="x")
        self.label(bar, t("hv_status"), SOFT).pack(side="left")
        self.status_buttons = {}
        for key in STATUSES:
            b = tk.Radiobutton(bar, text=t("hv_" + key), value=key, variable=self.status, command=self.apply,
                               indicatoron=False, font=self.font, bg=FIELD, fg=TEXT, selectcolor=ACTIVE,
                               activebackground=HOVER, activeforeground=GREEN, relief="flat", padx=10, pady=3,
                               cursor="hand2", highlightthickness=2, highlightcolor=GREEN, highlightbackground=BG)
            b.pack(side="left", padx=(6, 0))
            self.status_buttons[key] = b
        self.label(bar, t("hv_video"), SOFT).pack(side="left", padx=(18, 6))
        self.video_menu = tk.Menubutton(bar, textvariable=self.video_label, font=self.font, bg=FIELD, fg=TEXT,
                                        activebackground=HOVER, activeforeground=GREEN, relief="flat", padx=10,
                                        pady=3, cursor="hand2", highlightthickness=2, highlightcolor=GREEN,
                                        highlightbackground=BG, takefocus=True, width=22, anchor="w")
        self.video_menu.menu = tk.Menu(self.video_menu, tearoff=False, font=self.font)
        self.video_menu["menu"] = self.video_menu.menu
        self.video_menu.pack(side="left")
        self.label(bar, t("hv_search"), SOFT).pack(side="left", padx=(18, 6))
        self.find = tk.Entry(bar, textvariable=self.search, font=self.font, bg=FIELD, fg=TEXT, width=24,
                             insertbackground=GREEN, relief="flat", highlightthickness=2, highlightcolor=GREEN,
                             highlightbackground=LINE)
        self.find.pack(side="left", ipady=3)
        self.button(bar, t("hv_clear"), self.clear).pack(side="left", padx=6)
        self.bulk = self.button(bar, "", self.ask_bulk)
        self.label(top, t("hv_search_hint"), SOFT, padx=14, bg=BG).pack(fill="x", pady=(2, 6))

        # Confirmation and feedback stay at the bottom, in plain text, until the next action. No timers.
        foot = tk.Frame(top, bg=FIELD, padx=14, pady=6)
        foot.pack(side="bottom", fill="x")
        self.label(foot, textvariable=self.message, bg=FIELD, wraplength=640).pack(side="left", fill="x", expand=True)
        self.undo_button = self.button(foot, t("hv_undo"), self.do_undo)
        self.confirm_yes = self.button(foot, "", self.confirm, primary=True)
        self.confirm_no = self.button(foot, t("hv_cancel"), self.cancel)
        self.label(top, t("hv_keys"), SOFT, padx=14, bg=BG).pack(side="bottom", fill="x", pady=(0, 4))

        panes = tk.PanedWindow(top, orient="horizontal", bg=LINE, sashwidth=6, bd=0, sashcursor="sb_h_double_arrow")
        panes.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        left = tk.Frame(panes, bg=BG)
        self.canvas = tk.Canvas(left, bg=BG, highlightthickness=0, bd=0)
        scroll = tk.Scrollbar(left, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BG)
        self.inner_id = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self.resized)
        self.detail = tk.Frame(panes, bg=BG, padx=12)
        panes.add(left, minsize=360, stretch="always")
        panes.add(self.detail, minsize=320, stretch="always")

    def resized(self, event):
        self.canvas.itemconfigure(self.inner_id, width=event.width)
        for card in self.cards.values():
            card["text"].configure(wraplength=self.wrap())

    def wrap(self):
        return max(160, self.canvas.winfo_width() - THUMB[0] - 160)

    # ---- data
    def guard(self, failure, action, *values):
        try:
            return True, action(*values)
        except Missing as e:
            logging.warning("GRIN module missing: %s", e)
            self.tell(t("unavailable"))
        except store.Busy:
            self.tell(t("busy"))
        except Exception:
            logging.exception("GRIN: %s", failure)
            self.tell(t(failure))
        return False, None

    def reload(self, keep=False):
        ok, rows = self.guard("history_failed", lambda: backend("history", "entries")())
        if ok:
            self.notes = [n for n in (rows if isinstance(rows, list) else []) if valid(n) and isinstance(n.get("folder"), str)]
            for n in self.notes:
                n["frame"] = n["frame"] if isinstance(n.get("frame"), str) else None
                n["created"] = n["created"] if isinstance(n.get("created"), str) else ""
        self.fill_videos()
        self.apply(keep)
        return ok

    def fill_videos(self):
        menu = self.video_menu.menu
        menu.delete(0, "end")
        choices = [(t("hv_all_videos"), "")] + videos(self.notes)
        if self.video.get() not in [p for _, p in choices]:
            self.video.set("")
        for name, path in choices:
            menu.add_radiobutton(label=name, value=path, variable=self.video,
                                 command=lambda n=name: self.pick_video(n))
        self.video_label.set(next(n for n, p in choices if p == self.video.get()))

    def pick_video(self, name):
        self.video_label.set(name)
        self.apply()

    def later(self):
        """Typing filters after a short pause, so the list is not rebuilt on every key."""
        if self.debounce:
            self.top.after_cancel(self.debounce)
        self.debounce = self.top.after(250, self.apply)

    def clear(self):
        self.search.set("")
        self.video.set("")
        self.video_label.set(t("hv_all_videos"))
        self.status.set("open")
        self.apply()

    def apply(self, keep=False):
        """keep=True after a change: same page length and scroll position. A new filter starts at the top."""
        if self.debounce:
            self.top.after_cancel(self.debounce)
            self.debounce = None
        if not keep:
            self.limit = PAGE_SIZE
        self.shown = select(self.notes, self.status.get(), self.search.get(), self.video.get())
        if self.selected not in {n["id"] for n in self.shown}:
            self.selected = self.shown[0]["id"] if self.shown else None
        self.count.set(t("hv_count", len(self.shown), len(self.notes)))
        open_shown = [n for n in self.shown if not n["resolved"]]
        if len(open_shown) > 1 and not self.pending:
            self.bulk.configure(text=t("hv_bulk", len(open_shown)))
            self.bulk.pack(side="left", padx=(6, 0))
        else:
            self.bulk.pack_forget()
        self.render(keep)

    # ---- the list
    def render(self, keep=False):
        position = self.canvas.yview()[0] if keep else 0.0
        for child in self.inner.winfo_children():
            child.destroy()
        self.cards = {}
        if not self.notes:
            self.label(self.inner, t("history_none"), SOFT, wraplength=420).pack(fill="x", pady=20)
        elif not self.shown:
            self.label(self.inner, t("hv_empty_filter"), SOFT, wraplength=420).pack(fill="x", pady=20)
            self.button(self.inner, t("hv_clear"), self.clear).pack(anchor="w")
        for note in self.shown[:self.limit]:
            self.card(note)
        rest = len(self.shown) - self.limit
        if rest > 0:
            self.button(self.inner, t("hv_more", min(rest, PAGE_SIZE)), self.more).pack(anchor="w", pady=8)
        self.thumbs.keep({(n["frame"], THUMB) for n in self.shown[:self.limit]} |
                         {(n["frame"], LARGE) for n in self.shown if n["id"] == self.selected})
        self.top.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(position)
        self.show_detail()

    def more(self):
        self.limit += PAGE_SIZE
        self.apply(keep=True)

    def card(self, note):
        chosen = note["id"] == self.selected
        bg = ACTIVE if chosen else BG
        box = tk.Frame(self.inner, bg=bg, padx=8, pady=8, highlightthickness=1, highlightbackground=LINE,
                       cursor="hand2")
        box.pack(fill="x", pady=(0, 6))
        holder = tk.Frame(box, width=THUMB[0], height=THUMB[1], bg=FIELD)
        holder.pack_propagate(False)
        holder.pack(side="left")
        pic = tk.Label(holder, bg=FIELD, fg=SOFT, font=self.font,
                       text=t("hv_loading") if note["frame"] else t("hv_no_still"))
        pic.pack(fill="both", expand=True)
        body = tk.Frame(box, bg=bg)
        body.pack(side="left", fill="both", expand=True, padx=(10, 0))
        state = t("hv_state_done" if note["resolved"] else "hv_state_open")
        head = self.label(body, f"{clock(note['t'])}  ·  {Path(note['video']).name}  ·  {state}",
                          SOFT if note["resolved"] else GREEN, bold=True)
        head.pack(fill="x")
        text = self.label(body, preview(note["text"]), SOFT if note["resolved"] else TEXT, wraplength=self.wrap())
        text.pack(fill="x", pady=(2, 6))
        action = self.button(body, t("hv_reopen" if note["resolved"] else "hv_mark_done"),
                             lambda: self.toggle(note["id"]))
        action.pack(anchor="w")
        parts = (box, holder, pic, body, head, text)
        self.cards[note["id"]] = dict(box=box, parts=parts, pic=pic, text=text, action=action, bg=bg)
        for w in parts:
            w.bind("<Button-1>", lambda e, i=note["id"]: self.choose(i))
            w.bind("<Button-3>", lambda e, n=note: self.context(e, n))
            w.bind("<Enter>", lambda e, i=note["id"]: self.hover(i, True))
            w.bind("<Leave>", lambda e, i=note["id"]: self.hover(i, False))
        if note["frame"]:
            self.thumbs.get(note["frame"], THUMB, lambda image, p=pic: self.put(p, image))

    def put(self, label, image):
        if not label.winfo_exists():
            return
        if image is None:
            label.configure(text=t("hv_no_still"), image="")
        else:
            label.configure(image=image, text="")
            label.image = image

    def hover(self, id, inside):
        card = self.cards.get(id)
        if not card or not card["box"].winfo_exists():
            return
        if not inside:
            under = self.top.winfo_containing(*self.top.winfo_pointerxy())
            inside = under is not None and str(under).startswith(str(card["box"]))
        color = HOVER if inside and id != self.selected else card["bg"]
        for w in card["parts"]:
            if w is not card["pic"] and w.winfo_class() != "Button":
                w.configure(bg=color)

    def context(self, event, note):
        self.choose(note["id"])
        menu = tk.Menu(self.top, tearoff=False, font=self.font)
        menu.add_command(label=t("hv_reopen" if note["resolved"] else "hv_mark_done"),
                         command=lambda: self.toggle(note["id"]))
        menu.add_command(label=t("hv_copy"), command=lambda: self.copy(note))
        menu.add_command(label=t("hv_open_folder"), command=lambda: self.open_folder(note))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def choose(self, id):
        if id == self.selected:
            return
        old, self.selected = self.selected, id
        for key in (old, id):
            card = self.cards.get(key)
            if card:
                card["bg"] = ACTIVE if key == id else BG
                for w in card["parts"]:
                    if w is not card["pic"]:
                        w.configure(bg=card["bg"])
        self.show_detail()
        self.reveal(id)

    def reveal(self, id):
        card = self.cards.get(id)
        if not card:
            return
        self.top.update_idletasks()
        total = max(1, self.inner.winfo_height())
        y, h = card["box"].winfo_y(), card["box"].winfo_height()
        first, last = self.canvas.yview()
        if y / total < first or (y + h) / total > last:
            self.canvas.yview_moveto(max(0.0, y / total - 0.05))

    def step(self, delta):
        ids = [n["id"] for n in self.shown[:self.limit]]
        if not ids:
            return
        i = ids.index(self.selected) if self.selected in ids else -delta
        self.choose(ids[max(0, min(len(ids) - 1, i + delta))])

    def wheel(self, event, units=None):
        under = self.top.winfo_containing(event.x_root, event.y_root)
        if under is None or not str(under).startswith(str(self.canvas)):
            return
        if units is None:
            units = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(units * 3, "units")

    # ---- the detail
    def note(self, id):
        return next((n for n in self.notes if n["id"] == id), None)

    def show_detail(self):
        for child in self.detail.winfo_children():
            child.destroy()
        self.detail_text = None
        note = self.note(self.selected)
        if not note:
            self.label(self.detail, t("hv_pick") if self.shown else "", SOFT, wraplength=320).pack(fill="x", pady=20)
            return
        holder = tk.Frame(self.detail, width=LARGE[0], height=LARGE[1], bg=FIELD)
        holder.pack_propagate(False)
        holder.pack(anchor="w", pady=(0, 10))
        pic = tk.Label(holder, bg=FIELD, fg=SOFT, font=self.font,
                       text=t("hv_loading") if note["frame"] else t("hv_no_still"))
        pic.pack(fill="both", expand=True)
        if note["frame"]:
            self.thumbs.get(note["frame"], LARGE, lambda image: self.put(pic, image))
        state = t("hv_state_done" if note["resolved"] else "hv_state_open")
        self.label(self.detail, t("hv_at", clock(note["t"]), Path(note["video"]).name) + "  ·  " + state,
                   SOFT if note["resolved"] else GREEN, bold=True).pack(fill="x")
        self.label(self.detail, note["video"], SOFT, wraplength=460).pack(fill="x")
        if stamp(note["created"]):
            self.label(self.detail, t("hv_saved", stamp(note["created"])), SOFT).pack(fill="x")
        actions = tk.Frame(self.detail, bg=BG)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        self.button(actions, t("hv_reopen" if note["resolved"] else "hv_mark_done"),
                    lambda: self.toggle(note["id"]), primary=not note["resolved"]).pack(side="left")
        self.button(actions, t("hv_copy"), lambda: self.copy(note)).pack(side="left", padx=6)
        self.button(actions, t("hv_open_folder"), lambda: self.open_folder(note)).pack(side="left")
        # The note in full, large and selectable. Read only: it is the editor's own words.
        box = tk.Frame(self.detail, bg=BG)
        box.pack(fill="both", expand=True, pady=(8, 0))
        bar = tk.Scrollbar(box, orient="vertical")
        text = self.detail_text = tk.Text(box, wrap="word", font=self.big, bg=FIELD, fg=TEXT, relief="flat",
                                          padx=10, pady=8, height=6, yscrollcommand=bar.set, cursor="xterm",
                                          highlightthickness=2, highlightcolor=GREEN, highlightbackground=FIELD,
                                          selectbackground=LINE, insertwidth=0)
        bar.configure(command=text.yview)
        bar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        text.insert("1.0", note["text"])
        text.configure(state="disabled")

    # ---- actions
    def tell(self, sentence, undo=False):
        self.message.set(sentence)
        if undo and self.undo:
            self.undo_button.pack(side="right")
        else:
            self.undo_button.pack_forget()

    def change(self, pairs):
        """Set each (id, done). Returns the pairs that worked; stops at the first failure."""
        worked = []
        for id, done in pairs:
            ok, _ = self.guard("note_gone", lambda uid, flag: backend("history", "set_resolved")(uid, flag), id, done)
            if not ok:
                break
            worked.append((id, done))
        return worked

    def after_change(self, sentence, failed):
        message = self.message.get() if failed else sentence
        self.reload(keep=True)
        self.tell(message, undo=not failed)
        notify = getattr(self.owner, "notes_changed", None)
        if notify:
            notify()

    def toggle(self, id):
        note = self.note(id)
        if not note or self.pending:
            return
        done = not note["resolved"]
        if self.status.get() != "all" and self.selected == id:
            # The note leaves this filter. Select its neighbour so the hand stays where it was.
            ids = [n["id"] for n in self.shown]
            i = ids.index(id) if id in ids else 0
            rest = ids[i + 1:] + ids[:i][::-1]
            self.selected = rest[0] if rest else None
        worked = self.change([(id, done)])
        self.undo = [(id, not done)] if worked else []
        if not worked:
            self.selected = id
        self.after_change(t("hv_marked" if done else "hv_reopened", preview(note["text"], 60)), not worked)

    def ask_bulk(self):
        targets = [n["id"] for n in self.shown if not n["resolved"]]
        if len(targets) < 2:
            return
        self.pending = targets
        self.bulk.pack_forget()
        self.confirm_yes.configure(text=t("hv_confirm_yes", len(targets)))
        self.tell(t("hv_confirm", len(targets)))
        self.confirm_no.pack(side="right")
        self.confirm_yes.pack(side="right", padx=6)
        self.confirm_no.focus_set()     # the safe answer has the focus

    def cancel(self):
        self.pending = None
        self.confirm_yes.pack_forget()
        self.confirm_no.pack_forget()
        self.tell("")
        self.apply(keep=True)

    def confirm(self):
        targets, self.pending = self.pending or [], None
        self.confirm_yes.pack_forget()
        self.confirm_no.pack_forget()
        worked = self.change([(id, True) for id in targets])
        self.undo = [(id, False) for id, _ in worked]
        failed = len(worked) < len(targets)
        sentence = t("hv_marked_many", len(worked))
        if failed:
            self.tell(t("hv_partial", len(worked), len(targets)))
        self.after_change(sentence, failed)
        if failed and self.undo:
            self.undo_button.pack(side="right")

    def do_undo(self):
        pairs, self.undo = self.undo, []
        if not pairs or self.pending:
            return
        worked = self.change(pairs)
        if worked:
            self.selected = worked[0][0]
        failed = len(worked) < len(pairs)
        self.after_change(t("hv_undone"), failed)
        self.undo_button.pack_forget()

    def copy(self, note):
        self.top.clipboard_clear()
        self.top.clipboard_append(note["text"])
        self.tell(t("hv_copied"))

    def open_folder(self, note):
        ok, _ = self.guard("open_failed", cartridge.open_path, note["folder"])
        if ok:
            self.tell("")

    # ---- keys and window
    def key(self, event, action):
        typing = isinstance(event.widget, (tk.Entry, tk.Text))
        if typing and event.keysym in ("Up", "Down", "Return"):
            return
        if event.keysym == "z" and isinstance(event.widget, tk.Entry):
            return      # the search box keeps its own undo
        action()
        return "break"

    def enter(self):
        """Enter presses the focused button. Elsewhere it marks or reopens the selected note."""
        focus = self.top.focus_get()
        kind = focus.winfo_class() if focus else ""
        if kind in ("Button", "Radiobutton"):
            focus.invoke()
        elif kind != "Menubutton" and self.selected:
            self.toggle(self.selected)

    def escape(self):
        if self.pending:
            return self.cancel()
        self.close()

    def alive(self):
        try:
            return bool(self.top.winfo_exists())
        except tk.TclError:
            return False

    def raise_(self):
        self.top.deiconify()
        self.top.lift()
        self.top.focus_force()
        self.find.focus_set()

    def close(self):
        self.thumbs.close()
        if self.debounce:
            self.top.after_cancel(self.debounce)
        self.top.destroy()
