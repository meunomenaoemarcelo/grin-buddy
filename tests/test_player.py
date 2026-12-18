"""Built-in review player. No real WebView2, window or browser: every one of them is a mock."""
from importlib.util import find_spec
import subprocess
import sys
import types
import unittest
from unittest import mock

from grin import i18n, player

URL = "http://127.0.0.1:50123/#" + "k" * 32


class Root:
    """Stands in for Tk: after() only queues the callback."""

    def __init__(self):
        self.queue = []

    def after(self, ms, callback):
        self.queue.append(callback)

    def run(self, times=1):
        for _ in range(times):
            if self.queue:
                self.queue.pop(0)()


def process(code=None, pid=4321):
    p = mock.Mock(pid=pid)
    p.poll.return_value = code
    return p


class Address(unittest.TestCase):
    def test_accepts_the_review_page(self):
        self.assertEqual(player.check_url(URL), URL)
        self.assertEqual(player.check_url("http://127.0.0.1:8/#" + "A_-9" * 6), "http://127.0.0.1:8/#" + "A_-9" * 6)
        self.assertEqual(player.check_url("http://127.0.0.1:50123#" + "k" * 32), URL)

    def test_refuses_anything_else(self):
        key = "#" + "k" * 32
        for url in ("https://127.0.0.1:50123/" + key, "http://localhost:50123/" + key,
                    "http://127.0.0.2:50123/" + key, "http://example.com/" + key, "file:///C:/x.html",
                    "http://user@127.0.0.1:50123/" + key, "http://127.0.0.1:50123/x" + key,
                    "http://127.0.0.1:50123/?a=1" + key, "http://127.0.0.1/" + key, "http://127.0.0.1:0/" + key,
                    "http://127.0.0.1:99999/" + key, "http://127.0.0.1:050123/" + key, "http://[::1]:50123/" + key,
                    "http://127.0.0.1:50123/", "http://127.0.0.1:50123/#short", "http://127.0.0.1:50123/#" + "k" * 32
                    + "\n", "http://127.0.0.1:50123/#" + "k" * 31 + "!", " " + URL, None, 5, ""):
            with self.subTest(url=url), self.assertRaises(ValueError):
                player.check_url(url)

    def test_same_origin(self):
        self.assertTrue(player.same_origin("http://127.0.0.1:50123/status?key=1", URL))
        self.assertFalse(player.same_origin("http://127.0.0.1:50124/", URL))
        self.assertFalse(player.same_origin("https://127.0.0.1:50123/", URL))
        self.assertFalse(player.same_origin("http://evil.test/", URL))
        self.assertFalse(player.same_origin(None, URL))


class Command(unittest.TestCase):
    def test_source_runs_the_module(self):
        with mock.patch.object(sys, "frozen", False, create=True):
            self.assertEqual(player.command(URL), [sys.executable, "-m", "grin.player", URL])

    def test_frozen_uses_the_flag(self):
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(player.command(URL), [sys.executable, "--internal-player", URL])

    def test_spawn_hides_the_console_and_keeps_pipes_closed(self):
        with mock.patch.object(player.subprocess, "Popen") as popen, \
                mock.patch.object(sys, "frozen", False, create=True):
            player.spawn(URL)
        args, kw = popen.call_args
        self.assertEqual(args[0][-1], URL)
        for stream in ("stdin", "stdout", "stderr"):
            self.assertEqual(kw[stream], subprocess.DEVNULL)
        self.assertEqual(kw["creationflags"], getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertTrue((player.Path(kw["cwd"]) / "grin" / "player.py").is_file())


class Availability(unittest.TestCase):
    def test_needs_windows_webview_and_runtime(self):
        cases = (("win32", True, "120.0.1", "", True), ("linux", True, "120.0.1", "", False),
                 ("win32", False, "120.0.1", "", False), ("win32", True, "", "", False),
                 ("win32", True, "120.0.1", "browser", False), ("win32", True, "120.0.1", " Browser ", False))
        for platform, webview, runtime, env, expected in cases:
            with self.subTest(platform=platform, webview=webview, runtime=runtime, env=env), \
                    mock.patch.object(player.sys, "platform", platform), \
                    mock.patch.object(player, "has_webview", return_value=webview), \
                    mock.patch.object(player, "runtime_version", return_value=runtime), \
                    mock.patch.dict(player.os.environ, {"GRIN_PLAYER": env}):
                self.assertEqual(player.available(), expected)

    def test_a_broken_check_means_browser(self):
        with mock.patch.object(player.sys, "platform", "win32"), \
                mock.patch.object(player, "has_webview", side_effect=RuntimeError), \
                mock.patch.object(player.logging, "exception"):
            self.assertFalse(player.available())

    @unittest.skipUnless(sys.platform == "win32", "registry")
    def test_runtime_version_reads_the_registry(self):
        import winreg
        key = mock.MagicMock()
        key.__enter__.return_value = key
        with mock.patch.object(winreg, "OpenKey", side_effect=[OSError, key]), \
                mock.patch.object(winreg, "QueryValueEx", return_value=("131.0.2903.70", 1)):
            self.assertEqual(player.runtime_version(), "131.0.2903.70")
        with mock.patch.object(winreg, "OpenKey", return_value=key), \
                mock.patch.object(winreg, "QueryValueEx", return_value=("0.0.0.0", 1)):
            self.assertEqual(player.runtime_version(), "")


class Open(unittest.TestCase):
    def setUp(self):
        player._current = None
        self.root = Root()
        patches = [mock.patch.object(player.webbrowser, "open"), mock.patch.object(player, "available", return_value=True),
                   mock.patch.object(player, "spawn"), mock.patch.object(player, "focus", return_value=True),
                   mock.patch.object(player.logging, "exception")]
        self.browser, self.available, self.spawn, self.focus, _ = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)
        self.addCleanup(setattr, player, "_current", None)

    def test_refused_address_opens_nothing(self):
        self.assertEqual(player.open_review(self.root, "http://example.com/#" + "k" * 32), "")
        self.browser.assert_not_called()
        self.spawn.assert_not_called()

    def test_unavailable_opens_the_browser(self):
        self.available.return_value = False
        self.assertEqual(player.open_review(self.root, URL), "browser")
        self.browser.assert_called_once_with(URL)
        self.spawn.assert_not_called()

    def test_failed_start_opens_the_browser(self):
        self.spawn.side_effect = OSError("no exe")
        self.assertEqual(player.open_review(self.root, URL), "browser")
        self.browser.assert_called_once_with(URL)
        self.assertIsNone(player._current)

    def test_browser_failure_does_not_raise(self):
        self.available.return_value = False
        self.browser.side_effect = RuntimeError("no browser")
        self.assertEqual(player.open_review(self.root, URL), "browser")

    def test_child_that_cannot_show_falls_back_once(self):
        child = self.spawn.return_value = process()
        self.assertEqual(player.open_review(self.root, URL), "player")
        self.root.run(3)
        self.browser.assert_not_called()
        child.poll.return_value = player.UNAVAILABLE
        self.root.run(3)
        self.browser.assert_called_once_with(URL)
        self.assertEqual(self.root.queue, [])

    def test_window_closed_by_the_person_does_nothing(self):
        for code in (0, 1):
            with self.subTest(code=code):
                player._current = None
                self.spawn.return_value = process(code)
                player.open_review(self.root, URL)
                self.root.run(2)
                self.browser.assert_not_called()

    def test_same_review_focuses_the_open_window(self):
        self.spawn.return_value = process(pid=77)
        player.open_review(self.root, URL)
        self.assertEqual(player.open_review(self.root, URL), "player")
        self.spawn.assert_called_once()
        self.focus.assert_called_once_with(77)

    def test_new_review_closes_the_previous_window(self):
        old = self.spawn.return_value = process()
        player.open_review(self.root, URL)
        new = self.spawn.return_value = process()
        other = "http://127.0.0.1:50999/#" + "z" * 32
        self.assertEqual(player.open_review(self.root, other), "player")
        old.terminate.assert_called_once()
        self.assertIs(player._current.process, new)
        old.poll.return_value = player.UNAVAILABLE    # the old child's polling stops: no browser for it
        self.root.run(4)
        self.browser.assert_not_called()

    def test_closed_tk_does_not_raise(self):
        self.spawn.return_value = process()
        root = mock.Mock()
        root.after.side_effect = RuntimeError("application has been destroyed")
        self.assertEqual(player.open_review(root, URL), "player")

    def test_close(self):
        child = self.spawn.return_value = process()
        player.open_review(self.root, URL)
        player.close()
        child.terminate.assert_called_once()
        self.assertIsNone(player._current)
        player.close()


class FakeEvent:
    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self


def fake_webview(start=None, current=URL):
    window = mock.Mock()
    window.events = types.SimpleNamespace(shown=FakeEvent(), loaded=FakeEvent())
    window.get_current_url.return_value = current
    calls = {}

    def create_window(title, url=None, html=None, js_api=None, width=800, height=600, min_size=(200, 100),
                      background_color="#FFFFFF", text_select=False):
        calls["create"] = dict(title=title, url=url, html=html, js_api=js_api, width=width, height=height,
                               min_size=min_size, background_color=background_color, text_select=text_select)
        return window

    def run(func=None, gui=None, debug=False, private_mode=True):
        calls["start"] = dict(gui=gui, debug=debug, private_mode=private_mode)
        for handler in window.events.shown.handlers + window.events.loaded.handlers:
            handler()
        if start:
            start()

    module = types.ModuleType("webview")
    module.create_window, module.start = create_window, run
    module.settings = {"ALLOW_DOWNLOADS": True, "ALLOW_FILE_URLS": True, "OPEN_DEVTOOLS_IN_DEBUG": True,
                       "REMOTE_DEBUGGING_PORT": 9222, "OPEN_EXTERNAL_LINKS_IN_BROWSER": True}
    return module, window, calls


class Child(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(player, "follow_parent")
        self.follow = patch.start()
        self.addCleanup(patch.stop)
        patch = mock.patch.object(player.logging, "exception")
        patch.start()
        self.addCleanup(patch.stop)

    def test_bad_address_stops_before_webview(self):
        with mock.patch.dict(sys.modules, {"webview": None}):
            for argv in ([], ["http://example.com/#" + "k" * 32], ["--internal-player", "file:///C:/x"]):
                with self.subTest(argv=argv):
                    self.assertEqual(player.main(argv), player.BAD_URL)

    def test_missing_webview_means_browser(self):
        with mock.patch.dict(sys.modules, {"webview": None}):
            self.assertEqual(player.main([URL]), player.UNAVAILABLE)
            self.assertEqual(player.main(["--internal-player", URL]), player.UNAVAILABLE)

    def test_window_shows_only_the_page_without_a_bridge(self):
        module, window, calls = fake_webview()
        with mock.patch.dict(sys.modules, {"webview": module}):
            self.assertEqual(player.main([URL]), 0)
        self.assertEqual(calls["create"]["url"], URL)
        self.assertIsNone(calls["create"]["js_api"])
        self.assertIsNone(calls["create"]["html"])
        self.assertEqual(calls["create"]["background_color"], player.BACKGROUND)
        self.assertEqual(calls["start"], dict(gui="edgechromium", debug=False, private_mode=True))
        self.assertEqual(module.settings, {"ALLOW_DOWNLOADS": False, "ALLOW_FILE_URLS": False,
                                           "OPEN_DEVTOOLS_IN_DEBUG": False, "REMOTE_DEBUGGING_PORT": None,
                                           "OPEN_EXTERNAL_LINKS_IN_BROWSER": True})
        window.destroy.assert_not_called()
        self.follow.assert_called_once()

    def test_leaving_the_local_server_closes_the_window(self):
        module, window, _ = fake_webview(current="https://example.com/")
        with mock.patch.dict(sys.modules, {"webview": module}), mock.patch.object(player.logging, "error"):
            self.assertEqual(player.main([URL]), 0)
        window.destroy.assert_called_once()

    def test_blank_page_during_load_keeps_the_window(self):
        for current in ("about:blank", "data:text/html,", "", None):
            with self.subTest(current=current):
                module, window, _ = fake_webview(current=current)
                with mock.patch.dict(sys.modules, {"webview": module}):
                    self.assertEqual(player.main([URL]), 0)
                window.destroy.assert_not_called()

    def test_failure_before_the_window_means_browser(self):
        module, _, _ = fake_webview()
        module.start = mock.Mock(side_effect=Exception("WebView2 missing"))
        with mock.patch.dict(sys.modules, {"webview": module}):
            self.assertEqual(player.main([URL]), player.UNAVAILABLE)

    def test_crash_after_the_window_does_not_open_a_second_one(self):
        module, _, _ = fake_webview(start=mock.Mock(side_effect=Exception("renderer gone")))
        with mock.patch.dict(sys.modules, {"webview": module}):
            self.assertEqual(player.main([URL]), 1)

    def test_older_pywebview_without_options(self):
        module, window, _ = fake_webview()
        seen = {}
        module.create_window = lambda title, url=None, width=800, height=600: seen.update(url=url) or window
        module.start = lambda gui=None, debug=False: seen.update(gui=gui)
        with mock.patch.dict(sys.modules, {"webview": module}):
            self.assertEqual(player.main([URL]), 0)
        self.assertEqual(seen, dict(url=URL, gui="edgechromium"))

    @unittest.skipIf(find_spec("webview") is not None, "pywebview is installed: this would open a real window")
    def test_real_child_without_pywebview_exits_for_the_browser(self):
        code = subprocess.run(player.command(URL), cwd=player.Path(player.__file__).resolve().parent.parent,
                              capture_output=True, timeout=60, **player.HIDDEN).returncode
        self.assertEqual(code, player.UNAVAILABLE)


class Words(unittest.TestCase):
    def test_both_languages(self):
        for key in ("player_title", "player_opened", "player_browser"):
            with self.subTest(key=key):
                self.assertEqual(len(i18n.WORDS[key]), len(i18n.LANGUAGES))
                self.assertTrue(all(i18n.WORDS[key]))


if __name__ == "__main__":
    unittest.main()
