import hashlib
import io
import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from docs import releases
from grin import __version__

try:
    import yaml
except ImportError:
    yaml = None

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

    def test_installation_verification_in_both_languages(self):
        for name in ("README.md", "README.pt-BR.md"):
            text = (ROOT / name).read_text(encoding="utf8")
            # GitHub's tag archives are not byte-stable, so a pinned hash breaks installs (it did in 0.2.2).
            self.assertNotRegex(text, r'\.zip#sha256=')
            self.assertIn(f"archive/refs/tags/v{__version__}.zip", text)
            self.assertIn("gh attestation verify GRIN-windows.zip", text)
            self.assertIn(f"--source-ref refs/tags/v{__version__}", text)


@unittest.skipUnless(yaml, "PyYAML required to exercise release workflow")
class ReleaseWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text(encoding="utf8"))
        cls.jobs = workflow["jobs"]

    def test_windows_build_and_publication_are_separate(self):
        build, publish, site = (self.jobs[key] for key in ("windows", "publish", "site"))
        self.assertEqual(build["permissions"], {"contents": "read"})
        checkout = next(step for step in build["steps"] if step.get("uses", "").startswith("actions/checkout@"))
        self.assertIs(checkout["with"]["persist-credentials"], False)
        self.assertTrue(any("--require-hashes -r packaging/requirements-build.txt" in step.get("run", "")
                            for step in build["steps"]))
        self.assertEqual(publish["needs"], "windows")
        self.assertEqual(publish["if"], "github.event_name == 'release'")
        self.assertEqual(publish["permissions"], {"contents": "write", "attestations": "write", "id-token": "write"})
        download, attest, upload = publish["steps"]
        self.assertEqual(download["with"]["name"], build["steps"][-1]["with"]["name"])
        self.assertTrue(attest["uses"].startswith("actions/attest@"))
        self.assertEqual(attest["with"]["subject-path"], "GRIN-windows.zip")
        self.assertEqual(upload["shell"], "python -I {0}")
        self.assertEqual(site["needs"], "publish")
        self.assertIn("git fetch origin main", site["steps"][-1]["run"])

    def test_publish_retries(self):
        archive = "GRIN-windows.zip"
        sums = "SHA256SUMS"
        data = b"fake zip"
        checksum = (hashlib.sha256(data).hexdigest() + "  " + archive + "\n").encode("ascii")
        assets = [{"name": name, "digest": "sha256:" + hashlib.sha256(content).hexdigest()}
                  for name, content in [(archive, data), (sums, checksum)]]
        script = self.jobs["publish"]["steps"][-1]["run"]
        folder = self.enter_temp_folder()
        (folder / archive).write_bytes(data)
        env = dict(GH_REPO="test/repo", RELEASE_ID="42", RELEASE_TAG="v1")
        for existing, missing in [([], [archive, sums]), (assets[:1], [sums]), (assets[1:], [archive]),
                                  (assets, []), ([dict(assets[1], digest="sha256:bad")], None),
                                  ([{"name": archive}], None)]:
            pages = [[], existing]
            with self.subTest(existing=existing), mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch("subprocess.check_output", return_value=json.dumps(pages)) as query, \
                    mock.patch("subprocess.run") as upload:
                if missing is None:
                    with self.assertRaisesRegex(SystemExit, "SHA-256"):
                        exec(script, {})
                else:
                    exec(script, {})
                query.assert_called_once_with(["gh", "api", "repos/test/repo/releases/42/assets", "--paginate", "--slurp"])
                self.assertEqual((folder / sums).read_bytes(), checksum)
                if missing:
                    upload.assert_called_once_with(["gh", "release", "upload", "--", "v1", *missing], check=True)
                else:
                    upload.assert_not_called()

    def enter_temp_folder(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)
        return Path(temp.name)
