import io
import json
from pathlib import Path
import tempfile
import re
import unittest
from unittest import mock

from docs import releases

ROOT = Path(__file__).resolve().parents[1]


class ReleaseFixes(unittest.TestCase):
    def refresh(self, items):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(releases, "ROOT", Path(temp)), \
                mock.patch.object(releases.subprocess, "check_output", return_value=json.dumps([items])), \
                mock.patch.object(releases.subprocess, "run") as build, mock.patch("sys.stderr", io.StringIO()) as log:
            metadata = Path(temp) / "releases.json"
            metadata.write_text("[]", encoding="utf8")
            releases.main()
            self.assertIn("Skipping", log.getvalue())
            return json.loads(metadata.read_text(encoding="utf8")), build.call_count

    def test_malformed_releases_do_not_block_site(self):
        item = dict(draft=False, prerelease=False, name="", published_at="2026-12-17", assets=[], body=None)
        bad = [dict(item, tag_name="v0.3"), dict(item, tag_name="v9.8.7")]
        self.assertEqual(self.refresh(bad), ([], 0))
        good = dict(item, tag_name="v9.8.8", body="## EN\n- a\n- b\n## PT\n- c\n- d")
        items, builds = self.refresh(bad + [good])
        self.assertEqual(builds, 1)
        self.assertEqual([row["tag"] for row in items], ["v9.8.8"])

    def test_windows_build_and_publication_are_separate(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf8")
        build, rest = workflow.split("  windows:\n")[1].split("  publish:\n")
        publish, site = rest.split("  site:\n")
        self.assertNotIn(": write", build)
        self.assertIn("persist-credentials: false", build)
        self.assertIn("--require-hashes -r packaging/requirements-build.txt", build)
        self.assertNotIn("pip install", publish)
        self.assertNotIn("--clobber", publish)
        self.assertIn("actions/attest@", publish)
        self.assertIn("GRIN-windows.zip SHA256SUMS", publish)
        self.assertIn("git fetch origin main", site)
        lock = (ROOT / "packaging/requirements-build.txt").read_text(encoding="utf8")
        for line in lock.splitlines():
            if line and not line.startswith("#"):
                self.assertRegex(line, r"^\S+==\S+ --hash=sha256:[a-f0-9]{64}$")

    def test_installation_verification_in_both_languages(self):
        version = re.search(r'__version__ = "([^"]+)"', (ROOT / "grin/__init__.py").read_text(encoding="utf8"))[1]
        self.assertRegex(version, r"^\d+\.\d+\.\d+(?:\.dev\d+)?$")
        tag = "v" + version
        if ".dev" in version:
            # The site index lists published releases newest first. Dev builds have no public tag.
            tag = json.loads((ROOT / "docs/releases.json").read_text(encoding="utf8"))[0]["tag"]
            self.assertRegex(tag, r"^v\d+\.\d+\.\d+$")
        for name in ("README.md", "README.pt-BR.md"):
            text = (ROOT / name).read_text(encoding="utf8")
            # GitHub's tag archives are not byte-stable, so a pinned hash breaks installs (it did in 0.2.2).
            self.assertNotRegex(text, r'\.zip#sha256=')
            self.assertEqual(set(re.findall(r"archive/refs/tags/([^/\s]+?)\.zip", text)), {tag})
            self.assertIn(f"gh attestation verify GRIN-windows.zip --repo meunomenaoemarcelo/grin-buddy "
                          f"--source-ref refs/tags/{tag}\n", text)
            if ".dev" in version:
                self.assertIn(version, text)
