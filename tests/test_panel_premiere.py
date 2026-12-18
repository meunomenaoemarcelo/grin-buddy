"""Exercise a temporary CEP installation and both halves of the host bridge without Premiere."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from grin import panel_premiere as panel


class PremierePanel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "Adobe/CEP/extensions" / panel.BUNDLE
        self.enter_patch("grin.panel_premiere.target", return_value=self.folder)
        self.enter_patch("grin.i18n.language", return_value="pt")

    def enter_patch(self, name, **kwargs):
        mock = patch(name, **kwargs)
        self.addCleanup(mock.stop)
        return mock.start()

    def test_install_localized_once(self):
        folder = panel.install()
        self.assertEqual(folder, self.folder)
        manifest = ElementTree.parse(folder / "CSXS/manifest.xml")
        self.assertEqual(manifest.find(".//Host").get("Name"), "PPRO")
        for tag in ("MainPath", "ScriptPath"):
            self.assertTrue((folder / manifest.findtext(".//" + tag)).is_file())
        self.assertNotIn("enable-nodejs", (folder / "CSXS/manifest.xml").read_text())
        self.assertIn("default-src 'none'", (folder / "index.html").read_text())
        self.assertIn("Abrir review.json", (folder / "labels.js").read_text())
        self.assertIn("Adicionar estes marcadores", (folder / "host.jsx").read_text())
        (folder / "labels.js").write_text("mine")
        with self.assertRaises(ValueError):
            panel.install()
        self.assertEqual((folder / "labels.js").read_text(), "mine")

    def test_unsafe_folders(self):
        for dest in [Path("//host/share/panel"), Path("relative"), self.root / ".." / "invalid"]:
            with patch.object(panel, "target", return_value=dest), self.assertRaises(ValueError):
                panel.install()

    def test_no_linked_parent(self):
        other = self.root / "elsewhere"
        other.mkdir()
        try:
            (self.root / "Adobe").symlink_to(other, target_is_directory=True)
        except OSError:
            self.skipTest("No symlink privilege")
        with self.assertRaises(ValueError):
            panel.install()
        self.assertFalse(list(other.iterdir()))

    @unittest.skipUnless(shutil.which("node"), "Node required for the mock CEP host")
    def test_mock_host(self):
        subprocess.run(["node", "-"], input=HOST.encode(), cwd=panel.install(), check=True, timeout=20)


HOST = r"""
const fs = require("fs"), vm = require("vm"), assert = require("assert").strict;
const elements = {}, document = {
  getElementById(id) { return elements[id] || (elements[id] = this.createElement()); },
  createElement() { return {
    children:[], appendChild(x){this.children.push(x);},
    set textContent(v){this.text=v;this.children=[];}, get textContent(){return this.text;}
  }; },
  createTextNode(x) {return x;}
};
let mode = "cancel", moved, count = 0, lines = [];
let markers = {
  numMarkers:1, getFirstMarker(){return {start:{seconds:0}};},
  createMarker(t){const m={t};lines.push(m);return m;}
};
const seq = {sequenceID:"seq",timebase:"10584000000",end:"2540160000000",name:"Timeline",markers,
             setPlayerPosition(t){moved=t;return true;}};
const project = {documentID:"proj",name:"Project | A",activeSequence:seq};
const host = vm.createContext({app:{project},confirm(s){
  assert.ok(s.includes("Adicionar estes marcadores"));
  count++;
  if(mode==="switch") project.documentID="other";
  return mode!=="cancel";
}});
const browser = vm.createContext({document, window:{__adobe_cep__:{evalScript(script, callback){
  assert.ok(!script.includes("pwned"));
  callback(vm.runInContext(script,host));
}}}});
for (const f of ["host.jsx","labels.js","panel.js"])
  vm.runInContext(fs.readFileSync(f,"utf8"),f==="host.jsx"?host:browser);

const ev = () => new Promise(resolve=>setImmediate(resolve));
async function pick(doc) {
  elements.file.files=[{name:"review.json", size:100, text:async()=>JSON.stringify(doc)}];
  elements.file.onchange();
  await ev();
}
(async()=>{
  const text = 'ação 🐸 </script>"); throw Error("pwned"); //';
  assert.ok(elements.apply.disabled);
  for (const invalid of [[],[{t:-1,text}],[{t:"2",text}],[{t:0,text:"x".repeat(1001)}]]) {
    await pick({video_name:"bad",notes:invalid});
    assert.ok(elements.apply.disabled);
  }
  const notes = [{t:0,text:"occupied"},{t:1.5,text},{t:1.502,text:"merged"},{t:12,text:"outside"}];
  await pick({video_name:"cut.mp4",notes});
  assert.equal(elements.notes.children.length,4);
  assert.ok(elements.target.text.includes("Project | A / Timeline"));
  assert.equal(elements.notes.children[1].children[1],text);
  assert.equal(lines.length,0);
  await elements.notes.children[1].onclick();
  assert.equal(moved,"381024000000");
  await elements.apply.onclick();
  assert.equal(count,1);
  assert.equal(lines.length,0);
  mode="switch";
  await elements.apply.onclick();
  assert.equal(count,2);
  assert.equal(lines.length,0);
  assert.ok(elements.apply.disabled);
  mode="ok";
  await elements.bind.onclick();
  await elements.apply.onclick();
  assert.equal(lines.length,1);
  assert.equal(lines[0].t,1.5);
  assert.equal(lines[0].comments,text+"\rmerged");
  assert.ok(elements.status.text.endsWith("2"));
  await pick({video_name:"long",notes:Array.from({length:16},(_,i)=>({t:i/10+1,text:"a".repeat(1000)}))});
  await elements.apply.onclick();
  assert.equal(lines.length,17);
  seq.sequenceID="other";
  await elements.apply.onclick();
  assert.ok(elements.apply.disabled);
  assert.equal(lines.length,17);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
