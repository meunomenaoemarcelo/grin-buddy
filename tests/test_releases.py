import json
from pathlib import Path
import unittest
from unittest.mock import patch

from docs import releases


class ReleaseTests(unittest.TestCase):
    def test_site_refresh(self):
        from tempfile import TemporaryDirectory

        body = "## EN\r\n- One\r\n- Two\r\n## PT\r\n- Um\r\n- Dois\r\n## Install\r\n- More"
        item = dict(tag_name="v1.0.0", name="GRIN", published_at="2027-01-01",
                    draft=False, prerelease=False, assets=[], body=body)
        newer = dict(item, tag_name="v1.1.0", published_at="2027-02-01",
                     assets=[dict(name="GRIN-windows.zip", state="uploaded")])
        batches = [[item, dict(item, draft=True)], [newer, dict(item, prerelease=True)]]
        with TemporaryDirectory() as folder, patch.object(releases, "ROOT", Path(folder)), \
                patch.object(releases.subprocess, "check_output", return_value=json.dumps(batches)), \
                patch.object(releases.subprocess, "run") as build:
            releases.main()
            result = json.loads((Path(folder) / "releases.json").read_text("utf8"))
            build.assert_called_once()
        self.assertEqual([r["tag"] for r in result], ["v1.1.0", "v1.0.0"])
        self.assertEqual([r["windows"] for r in result], [True, False])
        self.assertEqual(result[0]["pt"], ["Um", "Dois"])
        self.assertEqual(result[0]["en"], ["One", "Two"])

    def test_missing_translation(self):
        with self.assertRaisesRegex(ValueError, "## PT"):
            releases.summaries(dict(tag_name="v1.0.0", body="## EN\n- One\n- Two"))
