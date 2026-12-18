"""No executable is launched. Test optional local-build FFmpeg selection."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from collections import UserDict

from grin import __main__ as entry, safety


class FrozenPlayer(unittest.TestCase):
    def test_startup_timer_survives_blank_until_local_page(self):
        from grin import player
        window, timer = Mock(), Mock()
        page = "http://127.0.0.1:4321/#0123456789abcdef"
        loaded = player.guard(window, page, timer)
        window.get_current_url.return_value = "about:blank"
        loaded()
        timer.cancel.assert_not_called()
        window.get_current_url.return_value = page
        loaded()
        timer.cancel.assert_called_once()
        window.destroy.assert_not_called()

    def test_webview_settings_can_be_a_custom_mapping(self):
        from grin import player
        module = Mock(settings=UserDict({"ALLOW_DOWNLOADS": True, "ALLOW_FILE_URLS": True}))
        player.settings(module)
        self.assertFalse(any(module.settings.values()))

    def test_internal_flag_reserved_for_frozen_executable(self):
        url = "http://127.0.0.1:4321/#0123456789abcdef"
        with patch.object(sys, "argv", ["grin", "--internal-player", url]), patch.object(entry, "main") as cli, \
                patch("grin.player.main", return_value=3) as child:
            with patch.object(sys, "frozen", False, create=True):
                entry.launch()
                cli.assert_called_once_with()
                child.assert_not_called()
            with patch.object(sys, "frozen", True, create=True):
                self.assertEqual(entry.launch(), 3)
                child.assert_called_once_with([url])
                sys.argv.append("extra")
                self.assertEqual(entry.launch(), 2)
                child.assert_called_once_with([url])

    def test_no_external_player_url(self):
        with patch.object(sys, "argv", ["grin", "--internal-player", "https://example.org/"]), \
                patch.object(sys, "frozen", True, create=True):
            self.assertEqual(entry.launch(), 2)


class FrozenFFmpeg(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.exe = self.root / "ffmpeg-win-x86_64-v9.0.2.exe"
        self.exe.write_bytes(b"test executable")
        patches = (patch.object(sys, "_MEIPASS", str(self.root), create=True),
                   patch.object(sys, "frozen", True, create=True), patch.dict(os.environ, PATH=""))
        for mock in patches:
            mock.start()
            self.addCleanup(mock.stop)

    def test_fixed_binary_only(self):
        self.assertIsNone(safety.find_program("ffmpeg"))  # hash mismatch
        with patch("grin.safety.hashlib.sha256") as digest:
            digest.return_value.hexdigest.return_value = "3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec"
            self.assertEqual(safety.find_program("ffmpeg"), str(self.exe))
            self.assertIsNone(safety.find_program("ffprobe"))
            self.assertIsNone(safety.find_program("ffmpeg.exe"))
            self.assertIsNone(safety.find_program("other"))
            self.assertEqual(digest.call_count, 1)

    def test_unfrozen_and_unsafe_roots(self):
        with patch("grin.safety.hashlib.sha256") as digest:
            for base in ("", ".", "//host/share"):
                with patch.object(sys, "_MEIPASS", base):
                    self.assertIsNone(safety.find_program("ffmpeg"))
            with patch.object(sys, "frozen", False):
                self.assertIsNone(safety.find_program("ffmpeg"))
            digest.assert_not_called()
