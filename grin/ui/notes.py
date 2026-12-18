"""Pending notes across cuts, native marker exports and the tour.

The modules behind these screens load on first use, so a missing or broken one only disables its button.
"""
import importlib
import logging
import math
from pathlib import Path
import textwrap

from grin import cartridge, i18n, review, store
from grin.i18n import t
from grin.ui.theme import TEXT, SOFT, GREEN, COLS

SHOWN = 5
EXPORTS = {"premiere": "premiere", "resolve": "resolve_native"}


class Missing(Exception):
    """Another part of GRIN does not provide this yet."""


def backend(module, name):
    try:
        return getattr(importlib.import_module("grin." + module), name)
    except (ImportError, AttributeError):
        raise Missing(module) from None


def clock(seconds):
    s = int(seconds)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def valid(note):
    return (isinstance(note, dict) and isinstance(note.get("id"), str) and isinstance(note.get("text"), str)
            and isinstance(note.get("video"), str) and isinstance(note.get("resolved"), bool)
            and type(note.get("t")) in (int, float) and math.isfinite(note["t"]) and note["t"] >= 0)


class Notes:
    history_all, notes_list, exported = False, [], None

    def guarded(self, failure, action, *values):
        """(True, result), or (False, None) after a sentence in the person's language. Details go to the log."""
        try:
            return True, action(*values)
        except Missing as e:
            logging.warning("GRIN module missing: %s", e)
            self.say(t("unavailable"), 8)
        except store.Busy:
            self.say(t("busy"), 8)
        except Exception:
            logging.exception("GRIN: %s", failure)
            self.say(t(failure), 8)
        return False, None

    def paragraph(self, text, color=SOFT, exact=False):
        """Every line of text, not just four. exact=True keeps paths whole: same characters, fixed width."""
        text, width = str(text), COLS - 7
        parts = [text[i:i + width] for i in range(0, len(text), width)] if exact else textwrap.wrap(text, width)
        for part in parts:
            self.line(part, color)

    # ---- notes across cuts
    def load_history(self):
        ok, rows = self.guarded("history_failed", lambda: backend("history", "items")(include_resolved=self.history_all))
        if ok:
            self.notes_list = [n for n in (rows if isinstance(rows, list) else []) if valid(n)]
        return ok

    def show_history(self, everything=False):
        self.history_all = everything
        if self.load_history():
            self.mode, self.page = "history", 0
            self.draw()

    def toggle_note(self, note):
        done = not note["resolved"]
        ok, _ = self.guarded("note_gone", lambda: backend("history", "set_resolved")(note["id"], done))
        self.load_history()
        self.page = min(self.page, max(0, (len(self.notes_list) - 1) // SHOWN))
        browser = getattr(self, "browser", None)
        if browser and browser.alive():
            browser.reload(keep=True)
        if ok:
            self.say(t("note_done" if done else "note_open"), 3)
        else:
            self.draw()

    def history_rows(self):
        notes = self.notes_list
        count = max(1, (len(notes) + SHOWN - 1) // SHOWN)
        self.page %= count
        self.line(t("history_all" if self.history_all else "history_title"), GREEN, t("notes", len(notes)), bold=True)
        if not notes:
            self.words(t("history_none" if self.history_all else "history_empty"))
        video = None
        for note in notes[self.page * SHOWN:(self.page + 1) * SHOWN]:
            if note["video"] != video:
                video = note["video"]
                self.line(Path(video).name, SOFT)
            text = " ".join(note["text"].split())
            self.line(f"{clock(note['t'])}  {text}", SOFT if note["resolved"] else TEXT,
                      t("reopen" if note["resolved"] else "mark_done"), lambda n=note: self.toggle_note(n))
        options = [(t("hv_button"), self.show_browser, GREEN)]
        if count > 1:
            options += [("<", lambda: self.turn((self.page - 1) % count), TEXT),
                        (f"{self.page + 1}/{count} >", lambda: self.turn((self.page + 1) % count), TEXT)]
        options += [(t("hide_done" if self.history_all else "show_done"),
                     lambda: self.show_history(not self.history_all), TEXT),
                    (t("back"), self.leave_mode, SOFT)]
        self.buttons(*options)

    def turn(self, page):
        self.page = page
        self.draw()

    # ---- the history browser: its own window, with stills and filters
    def show_browser(self):
        """One browser at a time. The frog window redraws every 0.8 s, so the browser lives in a Toplevel."""
        browser = getattr(self, "browser", None)
        if browser and browser.alive():
            return browser.raise_()
        try:
            from grin.ui import history_view   # a literal import, so the Windows build bundles it
        except ImportError:
            logging.warning("GRIN module missing: history_view")
            return self.say(t("unavailable"), 8)
        ok, browser = self.guarded("history_failed", history_view.HistoryView, self)
        if ok:
            self.browser = browser

    def notes_changed(self):
        """The browser changed a note. The quick list follows without leaving its page."""
        if self.mode == "history" and self.load_history():
            self.page = min(self.page, max(0, (len(self.notes_list) - 1) // SHOWN))
            self.draw()

    # ---- native marker exports
    def show_export(self):
        self.exported, self.mode = None, "export"
        self.draw()

    def export_to(self, kind):
        def go():
            last = review.latest()
            if not last:
                return "no_saved_review"
            notes = last.get("notes")
            if not isinstance(notes, list) or not notes:
                return "export_empty"
            run = backend(EXPORTS[kind], "export")
            return Path(run(Path(last["folder"]), notes))
        ok, result = self.guarded("export_failed", go)
        if not ok:
            return
        if isinstance(result, str):
            return self.say(t(result), 8)
        self.exported = (kind, result)
        self.draw()

    def export_rows(self):
        self.line(t("export_title"), GREEN, bold=True)
        if not self.exported:
            self.paragraph(t("export_hint"))
            return self.buttons((t("export_premiere"), lambda: self.export_to("premiere"), GREEN),
                                (t("export_resolve"), lambda: self.export_to("resolve"), GREEN),
                                (t("back"), self.leave_mode, SOFT))
        kind, path = self.exported
        self.line(t("exported", t("export_" + kind)), GREEN)
        self.line(path.name, TEXT, bold=True)
        # Keep the filename and actions visible even with a deeply nested GRIN_HOME.
        folder = str(path.parent)
        if len(folder) > 3 * (COLS - 7):
            folder = folder[:COLS - 8] + "…" + folder[-2 * (COLS - 7):]
        self.paragraph(folder, exact=True)
        self.paragraph(t(kind + "_how"))
        self.buttons((t("open_folder"), lambda: self.guarded("open_failed", cartridge.open_path, path.parent), GREEN),
                     (t("back"), self.leave_mode, SOFT))

    def leave_mode(self):
        self.mode, self.exported = None, None
        self.draw()

    # ---- tour
    def tour(self):
        def go():
            show, strings = backend("onboarding", "show"), backend("onboarding", "STRINGS")
            i18n.register(strings)    # show() expects its sentences to be registered already
            return show(self.root)
        self.guarded("tour_failed", go)
