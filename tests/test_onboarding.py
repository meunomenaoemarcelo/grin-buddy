"""The tour: its words in both languages, its pretend review and the promise that it saves nothing."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tkhelp import new_tk

from grin import i18n, onboarding

ROOT = Path(__file__).resolve().parents[1]


class Words(unittest.TestCase):
    def test_every_sentence_has_both_languages(self):
        for key, value in onboarding.STRINGS.items():
            self.assertIsInstance(value, tuple, key)
            self.assertEqual(len(value), len(i18n.LANGUAGES), key)
            self.assertTrue(all(isinstance(v, str) and v.strip() for v in value), key)
            self.assertEqual(value[0].count("{"), value[1].count("{"), key)
            self.assertEqual(value[0].count("}"), value[1].count("}"), key)

    def test_keys_cannot_overwrite_other_words(self):
        for key, value in onboarding.STRINGS.items():
            self.assertTrue(key.startswith("tour_"), key)
            # Registering twice is fine. Replacing someone else's sentence is not.
            self.assertEqual(i18n.WORDS.get(key, value), value, key)

    def test_every_key_the_tour_reads_exists(self):
        used = {"tour_title", "tour_step", "tour_back", "tour_next", "tour_done", "tour_hint", "tour_sample",
                "tour_play", "tour_pause", "tour_again", "tour_sample_task", "tour_sample_step",
                "tour_sample_ask", "tour_sample_options"}
        used |= {f"tour_{p}_{part}" for p in onboarding.PAGES for part in ("h", "b")}
        used |= {key for _, key in onboarding.SAMPLE} | set(onboarding.TIPS)
        self.assertEqual(used - onboarding.STRINGS.keys(), set())

    def test_nothing_changes_faster_than_the_frog(self):
        self.assertGreaterEqual(onboarding.STEP_MS, 800)

    def test_pretend_notes_land_in_order_inside_the_clip(self):
        times = [at for at, _ in onboarding.SAMPLE]
        self.assertEqual(times, sorted(times))
        self.assertTrue(all(0 < at < onboarding.LENGTH for at in times))
        self.assertEqual(onboarding.heard(0), [])
        self.assertEqual(onboarding.heard(times[0]), [onboarding.SAMPLE[0][1]])
        self.assertEqual(len(onboarding.heard(onboarding.LENGTH)), len(times))
        self.assertEqual(onboarding.clock(75), "1:15")

    def test_import_needs_no_screen(self):
        code = "import sys, grin.onboarding; print('tkinter' in sys.modules, 'grin.ui' in sys.modules)"
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.split(), ["False", "False"])


def screen():
    if sys.platform == "win32":
        return True
    return sys.platform.startswith("linux") and bool(os.environ.get("DISPLAY"))


@unittest.skipUnless(screen(), "needs a screen")
class Tour(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        for patch in (mock.patch.dict(os.environ, GRIN_HOME=str(self.dir / "home")),
                      mock.patch.dict(i18n.WORDS, onboarding.STRINGS)):
            patch.start()
            self.addCleanup(patch.stop)
        self.root = new_tk(self)
        self.addCleanup(self.root.destroy)
        self.root.withdraw()

    def files(self):
        return sorted(str(p.relative_to(self.dir)) for p in self.dir.rglob("*"))

    def test_every_page_in_both_languages_saves_nothing(self):
        before = self.files()
        for language in i18n.LANGUAGES:
            with mock.patch("grin.i18n.language", return_value=language):
                tour = onboarding.show(self.root)
                for page, name in enumerate(onboarding.PAGES):
                    self.root.update_idletasks()
                    self.assertEqual(tour.page, page)
                    self.assertEqual(tour.heading.cget("text"), i18n.t(f"tour_{name}_h"))
                    self.assertEqual(tour.counter.cget("text"), i18n.t("tour_step", page + 1, len(onboarding.PAGES)))
                    tour.next()
                self.assertFalse(tour.top.winfo_exists())
        self.root.update()
        self.assertEqual(self.files(), before)

    def test_back_stops_at_the_first_page(self):
        tour = onboarding.show(self.root)
        tour.back()
        self.assertEqual(tour.page, 0)
        tour.next()
        tour.back()
        self.assertEqual(tour.page, 0)
        tour.close()

    def test_pretend_review_plays_in_time(self):
        tour = onboarding.show(self.root)
        tour.go(onboarding.PAGES.index("review"))
        self.assertEqual(tour.notes(), [])
        pending = lambda: len(self.root.tk.splitlist(self.root.tk.call("after", "info")))  # noqa: E731
        before = pending()
        tour.play()
        self.assertTrue(tour.playing)
        first = onboarding.SAMPLE[0][0]
        for _ in range(first):
            tour.tick()
        self.assertEqual(pending(), before + 1)     # ticking by hand leaves one timer, not one per tick
        self.assertEqual(tour.second, first)
        self.assertEqual(tour.notes(), [i18n.t(onboarding.SAMPLE[0][1])])
        for _ in range(onboarding.LENGTH):
            tour.tick()
        self.assertFalse(tour.playing)
        self.assertEqual(tour.second, onboarding.LENGTH)
        self.assertEqual(tour.notes(), [i18n.t(key) for _, key in onboarding.SAMPLE])
        self.assertEqual(tour.play_button.cget("text"), i18n.t("tour_again"))
        tour.play()
        self.assertEqual((tour.second, tour.playing), (0, True))
        tour.play()
        self.assertEqual((tour.playing, tour.timer), (False, None))
        tour.close()

    def test_leaving_or_closing_cancels_the_timer(self):
        tour = onboarding.show(self.root)
        tour.go(onboarding.PAGES.index("review"))
        tour.play()
        tour.next()
        self.assertEqual((tour.playing, tour.timer), (False, None))
        tour.back()
        tour.play()
        tour.top.destroy()          # the window manager's close button
        self.assertIsNone(tour.timer)
        self.root.update()
        tour.close()                # closing twice is harmless


if __name__ == "__main__":
    unittest.main()
