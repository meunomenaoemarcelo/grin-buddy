"""Exercise the shell with isolated, hidden Tk windows."""
import os
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from grin import frog, store
from tkhelp import new_tk


class ShellTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, GRIN_HOME=folder.name)
        env.start()
        self.addCleanup(env.stop)
        store.configure(setup_done=True, language="en")
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        from grin.ui import Window
        self.w = Window(root, live=False)

    def test_resize_scroll_and_modes(self):
        w = self.w
        compact = w.w
        w.expand()
        self.assertGreaterEqual(w.w, compact)
        self.assertIn("resize", w.hot)
        w.visual["height"] = 1
        w.value.set("/")
        self.assertGreater(w.limit, 0)
        w.scroll(100)
        self.assertEqual(w.offset, w.limit)
        self.assertTrue(any(key[1] == "/preflight" for key in w.hot if isinstance(key, tuple)))
        w.value.set("")
        self.assertEqual(w.offset, 0)
        w.shrink()
        self.assertEqual(set(w.hot), {"grow"})
        w.shrink()
        self.assertTrue(w.expanded)
        w.compact()
        self.assertNotIn("resize", w.hot)
        self.assertEqual(w.w, compact)

    def test_settings_persist_without_changing_project_config(self):
        from grin.ui.shell import appearance
        w = self.w
        w.visual.update(size=14, still=True, top=False)
        w.apply_visual()
        self.assertEqual(w.fonts["n"].cget("size"), 14)
        with patch.object(w, "live", True):
            w.save_visual()
        self.assertEqual(appearance(), w.visual)
        self.assertNotIn("size", store.config())
        self.assertEqual(w.requested_face(100), frog.lines("sleep"))
        w.preferences()
        self.assertTrue(w.prefs.winfo_exists())
        w.prefs.destroy()

    def test_auto_mini_is_optional_and_respects_manual_choice(self):
        w = self.w
        with patch.object(w, "live", True), patch("grin.ui.shell.editor_active", return_value=True) as editor:
            w.auto_mini()
            editor.assert_not_called()
            w.visual["auto"] = True
            w.auto_mini()
            self.assertTrue(w.small)
            w.shrink()
            w.auto_mini()
            self.assertFalse(w.small)
            editor.return_value = False
            w.auto_mini()
            self.assertFalse(w.override)

    def test_keyboard_and_hover(self):
        w = self.w
        w.step(1)
        self.assertIn(w.key_focus, w.hot)
        w.key_focus = "home"
        w.activate()
        self.assertIsNone(w.mode)
        w.put("long text", 10, 22, room=10)
        event = SimpleNamespace(x=14, y=22, x_root=14, y_root=22)
        w.move(event)
        self.assertEqual(w.tip_text, "long text")
        w.leave(event)
        self.assertIsNone(w.tip_timer)

    def test_busy_states_and_toolbar_bounds(self):
        w = self.w
        for language in ("pt", "en"):
            store.configure(language=language)
            w.draw()
            for key in ("prefs", "home", "size", "small"):
                self.assertLessEqual(w.hot[key][2], w.w)
        w.server = SimpleNamespace(review=SimpleNamespace(state="recording"))
        self.assertEqual(w.mood(0)[0], "listen")
        w.server = None
        w.jobs = [dict(state="running", stale=False)]
        self.assertEqual(w.mood(0)[0], "work")
        w.jobs[0]["state"] = "error"
        self.assertEqual(w.mood(0)[0], "check")
