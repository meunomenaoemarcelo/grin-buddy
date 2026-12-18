import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from grin import cartridge, history, mcp, review, state, store


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for context in (patch.dict(os.environ, GRIN_HOME=str(self.root / "home")),
                        patch.object(review, "probe", return_value={}), patch.object(review.Review, "pictures")):
            context.start()
            self.addCleanup(context.stop)
        self.a, self.b = self.project("one"), self.project("two")

    def project(self, name):
        folder = self.root / name
        folder.mkdir()
        return cartridge.create(folder)

    def begin(self, name):
        video = self.root / (name + ".mp4")
        video.touch()
        session = review.Review(video)
        session.start()
        session.stop(dict(track=[], typed=[]))
        return session

    def save(self, session, *notes):
        session.save(dict(notes=[dict(t=t, text=text) for t, text in notes], fps=24, start="00:00:00:00"))

    def test_switch_before_save_and_reinsert(self):
        cartridge.insert(self.a)
        first = self.begin("v1")
        cartridge.insert(self.b)
        self.save(first, (4, "private"))
        self.assertIsNone(review.latest())
        self.assertIsNone(state.snapshot()["last_review"])
        self.assertNotIn("private", mcp.call("grin_notes", {}))
        self.assertEqual(history.items(), [])
        self.save(self.begin("v2"), (2, "other"))
        cartridge.insert(self.a)
        self.assertEqual(review.latest()["video_name"], "v1.mp4")
        self.assertEqual(history.items()[0]["text"], "private")
        cartridge.eject()
        self.assertIsNone(review.latest())

    def test_versions_reopen_and_stale_id(self):
        cartridge.insert(self.a)
        self.save(self.begin("v1"), (0, "start"), (1.2, "check"))
        uid = history.items()[0]["id"]
        history.set_resolved(uid, True)
        self.save(self.begin("v2"), (0, "start"))
        rows = json.loads(mcp.call("grin_notes", {"open_only": True}))
        self.assertEqual([n["text"] for n in rows], ["start", "check"])
        self.assertTrue(rows[0]["video"].endswith("v2.mp4"))
        self.assertNotEqual(rows[0]["id"], uid)
        cartridge.insert(self.b)
        with self.assertRaises(ValueError):
            history.set_resolved(uid, False)
        cartridge.insert(self.a)
        self.assertTrue(history.items(True)[1]["resolved"])
        history.set_resolved(uid, False)
        self.assertEqual(len(history.items()), 3)

    def test_resaving_keeps_unchanged_notes_and_separates_duplicates(self):
        session = self.begin("cut")
        self.save(session, (3, "A"), (3, "A"))
        uid = history.items()[0]["id"]
        history.set_resolved(uid, True)
        self.save(session, (2, "B"), (3, "A"), (3, "A"))
        self.assertEqual([n["text"] for n in history.items()], ["B", "A"])
        self.assertEqual(len(history.items(True)), 3)
        self.save(session, (3, "C"))
        with self.assertRaises(ValueError):
            history.set_resolved(uid, True)

    def test_legacy_standalone_and_invalid_cartridge(self):
        folder = store.folder("reviews") / "old"
        store.write(folder / "review.json", dict(video="old.mp4", notes=[dict(t=3, text="old")]))
        store.write(store.home() / "latest-review.json", dict(folder=str(folder)))
        self.assertEqual(history.items()[0]["text"], "old")
        cartridge.insert(self.b)
        self.assertIsNone(review.latest())
        store.write(store.home() / "active.json", {})
        self.assertEqual(history.items(), [])
        self.assertIsNone(review.latest())
        cartridge.eject()
        self.save(self.begin("cut"), (1, "new"))
        self.assertEqual([n["text"] for n in history.items()], ["new", "old"])

    def test_index_cannot_mix_project_ids(self):
        cartridge.insert(self.a)
        self.save(self.begin("v1"), (1, "private"))
        other = review.latest()["folder"]
        cartridge.insert(self.b)
        store.write(store.home() / f"reviews-{history.scope()}.json", dict(folder=other))
        self.assertIsNone(review.latest())
        self.assertEqual(history.items(), [])
