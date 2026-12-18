"""Execute the generated script against a tiny mock of the Premiere host, never Adobe."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from grin import premiere


MOCK = """
var alerts = [], made = [], seek = null;
function alert(s) { alerts.push(s); }
function confirm(s) {
    if (mode === "switch") app.project.activeSequence = {sequenceID:"other"};
    return mode !== "cancel";
}
var markers = {
    numMarkers: 1,
    getFirstMarker: function () { return {start:{seconds:0}}; },
    createMarker: function (t) {
        var marker = {t:t};
        made.push(marker);
        return marker;
    }
};
var seq = {name:"Cut", sequenceID:"seq", end:"2540160000000", timebase:"8475667200",
           markers:markers, setPlayerPosition:function (t) {seek = t;}};
var app = {project:{activeSequence:mode === "none" ? null : seq}};
"""


class PremiereScript(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        language = patch("grin.i18n.language", return_value="pt")
        language.start()
        self.addCleanup(language.stop)

    def test_unique_local_ascii_exports(self):
        notes = [{"t": 0, "text": '#include "x"\nOlá'}]
        script = premiere.export(self.folder, notes)
        source = script.read_text("ascii")
        self.assertNotIn("#include", source)
        self.assertIn("Adicionar marcadores", source)
        self.assertNotEqual(script, premiere.export(self.folder, notes))
        self.assertEqual(script.read_text("ascii"), source)
        with self.assertRaises(ValueError):
            premiere.export(Path("//server/share"), notes)
        with self.assertRaises(ValueError):
            premiere.export(self.folder / ".." / self.folder.name, notes)

    def test_reject_invalid_reviews(self):
        valid = {"t": 1, "text": "Audio"}
        for notes in ([], [valid] * 5001, [valid, {}], [valid, {"t": float("nan"), "text": "bad"}],
                      [{"t": 1, "text": "x" * 1001}], [{"t": False, "text": "x"}]):
            with self.assertRaises(ValueError):
                premiere.export(self.folder, notes)
        self.assertEqual(list(self.folder.iterdir()), [])

    @unittest.skipUnless(shutil.which("node"), "Node.js needed for the mock host")
    def test_marker_api(self):
        text = 'ação "); throw new Error(); //'
        notes = [{"t": 1.001, "text": text}, {"t": 0, "text": "occupied"},
                 {"t": 1.005, "text": "second"}, {"t": 10, "text": "outside"}]
        source = premiere.export(self.folder, notes).read_text("ascii")
        for mode in ("cancel", "switch", "none", "go"):
            code = f'var mode = "{mode}";\n' + MOCK + source + "console.log(JSON.stringify([made,seek,alerts]));"
            made, seek, alerts = json.loads(subprocess.check_output(["node", "-"], input=code.encode()))
            if mode == "go":
                self.assertEqual(made, [{"t": 1.001, "name": "GRIN 1", "comments": text + "\rsecond"}])
                self.assertEqual(seek, "254270016000")
            else:
                self.assertEqual(made, [])
                self.assertIsNone(seek)
                self.assertEqual(bool(alerts), mode != "cancel")
