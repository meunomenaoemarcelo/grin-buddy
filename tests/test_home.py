"""Exercise the task menu with real Tk rows and isolated project state."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from grin import cartridge, i18n, store
from tkhelp import new_tk


class HomeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        env = patch.dict(os.environ, GRIN_HOME=str(self.folder / "data"))
        env.start()
        self.addCleanup(env.stop)
        store.configure(language="en")
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        from grin.ui import Window
        self.w = Window(root, live=False)

    def actions(self):
        self.w.build()
        result = {}
        for kind, row in self.w.rows:
            if kind == "buttons":
                result.update((name, action) for name, action, _ in row)
            elif kind == "line" and row[3]:
                result[row[0]] = row[3]
        return result

    def click(self, key):
        self.actions()[i18n.t(key)]()

    def test_start_without_setup(self):
        for language in ("en", "pt"):
            store.configure(language=language)
            self.w.mode = "setup"
            for key in ("home_review", "home_check", "home_watch", "home_project", "home_more", "setup_tour"):
                self.assertIn(i18n.t(key), self.actions())
            self.click("home_more")
            for key in ("home_apps", "home_panels", "home_help", "history_title", "export_title"):
                self.assertIn(i18n.t(key), self.actions())
            self.click("home_help")
            self.assertEqual(self.w.mode, "help")
            self.click("back")
            self.assertEqual(self.w.mode, "tools")
            self.click("back")
            self.click("home_check")
            self.assertEqual(self.w.mode, "preflight")
            self.w.home()
        self.assertFalse(store.config()["export_folders"])
        self.assertIsNone(cartridge.active())

    def test_watch_is_optional_and_reversible(self):
        self.click("home_watch")
        with patch("tkinter.filedialog.askdirectory", return_value=str(self.folder)):
            self.click("choose")
        self.assertEqual(store.config()["export_folders"], [str(self.folder)])
        self.click("stop_folder")
        self.assertEqual(store.config()["export_folders"], [])
        self.assertTrue(self.folder.exists())

    def test_note_without_commands(self):
        project = self.folder / "Film"
        project.mkdir()
        self.w.load(str(project))
        with patch("tkinter.simpledialog.askstring", return_value="Use take 2"):
            self.click("decided")
        self.assertEqual(cartridge.active()[1]["decisions"][-1]["text"], "Use take 2")
        self.w.home()
        self.assertIn(i18n.t("history_title"), self.actions())

    def test_confirmation_precedes_install(self):
        self.click("home_more")
        self.click("home_panels")
        for label, kind in (("Premiere Pro", "premiere"), ("DaVinci Resolve", "resolve")):
            installer = Mock()
            installer.install.return_value = self.folder
            with patch.dict(sys.modules, {"grin.panel_" + kind: installer}), \
                    patch("tkinter.messagebox.askyesno", side_effect=[False, True]) as confirm, \
                    patch("tkinter.messagebox.showinfo") as shown:
                self.actions()[label]()
                installer.install.assert_not_called()
                self.assertEqual(confirm.call_args.kwargs["default"], "no")
                self.actions()[label]()
                installer.install.assert_called_once_with()
                shown.assert_called_once()

    def test_copy_only_on_click(self):
        with patch.object(self.w.root, "clipboard_clear") as clear, \
                patch.object(self.w.root, "clipboard_append") as append, \
                patch("grin.panel_resolve.payload", return_value="demo") as payload:
            self.click("home_more")
            self.click("home_panels")
            payload.assert_not_called()
            clear.assert_not_called()
            self.click("home_copy")
            append.assert_called_once_with("demo")

    def test_player_launch_and_reopen(self):
        player = Mock()
        with patch.dict(sys.modules, {"grin.player": player}), \
                patch("grin.review.serve") as serve, \
                patch("tkinter.filedialog.askopenfilename", return_value="cut.mp4"):
            serve.return_value.url = "http://127.0.0.1:1234/#test"
            serve.return_value.review.video = Path("cut.mp4")
            self.click("home_review")
            serve.assert_called_once_with("cut.mp4", open_browser=False)
            player.open_review.assert_called_once_with(self.w.root, serve.return_value.url)
            self.click("open_review")
            self.assertEqual(player.open_review.call_count, 2)
            self.w.server = None

    def test_explicit_browser_only_opens_local_review(self):
        self.w.server = Mock()
        self.w.server.review.video = Path("cut.mp4")
        self.w.server.url = "https://example.org/"
        with patch("webbrowser.open") as launch:
            self.w.open("review")
            self.click("home_browser")
            launch.assert_not_called()
            self.w.server.url = "http://127.0.0.1:1234/#abcdefghijklmnop"
            self.click("home_browser")
            launch.assert_called_once_with(self.w.server.url)
        self.w.server = None
