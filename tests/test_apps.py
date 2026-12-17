import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from grin import apps, cli


class Detection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patch = mock.patch.dict(os.environ, GRIN_HOME=str(self.root / "home"))
        patch.start()
        self.addCleanup(patch.stop)

    def test_windows_versions_and_components(self):
        names = ["Adobe Premiere Pro 2022", "Blender", "Blender 4.3", "Audacity 3.7.9",
                 "DaVinci Resolve Control Panels", "OBS Studio Plugin", "Ableton Live 12 Suite",
                 "Adobe Photoshop Lightroom Classic", "Adobe Photoshop Elements", "REAPER (x64)"]
        with mock.patch.object(apps, "has_cli", return_value=False), mock.patch.object(sys, "platform", "win32"), mock.patch.object(
                apps, "uninstall_names", return_value=names), mock.patch.object(
                apps, "windows_files", return_value=["Blender", "HandBrake"]):
            self.assertEqual(apps.detect(), ["Ableton Live", "Adobe Lightroom Classic", "Adobe Premiere Pro",
                                             "Audacity", "Blender", "HandBrake", "REAPER"])

    @unittest.skipUnless(sys.platform == "win32", "Windows file attributes")
    def test_local_executable(self):
        exe = self.root / "HandBrake/HandBrake.exe"
        exe.parent.mkdir()
        exe.touch()
        with mock.patch.dict(os.environ, ProgramFiles=str(self.root), LOCALAPPDATA=""):
            self.assertEqual(list(apps.windows_files()), ["HandBrake"])

    def test_mac_bundles(self):
        for name in ("Adobe After Effects 2025/Adobe After Effects 2025.app", "OBS.app",
                     "Unrelated/Blender.app", "Photos.app"):
            (self.root / name).mkdir(parents=True)
        (self.root / "CapCut.app").touch()
        self.assertEqual(set(apps.bundles(self.root)) - {None}, {"Adobe After Effects", "OBS Studio"})

    def test_linux_desktop_names_only(self):
        for name in ("org.kde.kdenlive.desktop", "org.blender.Blender.desktop",
                     "other.desktop", "audacity.desktop.bak"):
            (self.root / name).write_text("Exec=shotcut")
        self.assertEqual(set(apps.desktops(self.root)) - {None}, {"Kdenlive", "Blender"})
        with mock.patch("os.scandir", side_effect=PermissionError):
            self.assertEqual(list(apps.desktops(self.root)), [])

    def test_cli_no_persistence(self):
        for names, expected in [([], "No media apps detected.\n"), (["Blender"], "Blender\n")]:
            with mock.patch.object(apps, "detect", return_value=names), mock.patch(
                    "grin.i18n.language", return_value="en"), mock.patch("sys.stdout", io.StringIO()) as output:
                self.assertEqual(cli.main(["apps"]), 0)
                self.assertEqual(output.getvalue(), expected)
        self.assertFalse((self.root / "home").exists())
