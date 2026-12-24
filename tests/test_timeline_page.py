"""The Timeline page with a real mouse and keyboard, in Chrome without a window.
Runs only with playwright, Chrome and ffmpeg installed: pip install playwright."""
import hashlib
import json
import unittest

from grin.timeline import add, library, server
from test_timeline import FFMPEG, Base, blocks, make_video, quiet

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(FFMPEG and sync_playwright, "needs ffmpeg and playwright")
class Page(Base):
    def setUp(self):
        super().setUp()
        self.video = self.dir / "a.mp4"
        make_video(self.video, [("yellow", 4), ("cyan", 4), ("white", 4)])
        name, _ = add.add(self.video, "X", quiet, blocks((0, "One"), (4, "Two"), (8, "Three")))
        self.folder = library.find(name)
        page = server.serve(open_browser=False, port=0)
        self.addCleanup(page.server_close)
        self.addCleanup(page.shutdown)
        play = sync_playwright().start()
        self.addCleanup(play.stop)
        try:
            browser = play.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        except Error:
            self.skipTest("needs Chrome")
        self.addCleanup(browser.close)
        self.page = browser.new_page(viewport=dict(width=1366, height=800))
        self.page.set_default_timeout(10000)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        # The page's own rules block eval strings, so wait on what is drawn and saved, like a person would.
        self.page.goto(page.page("x"))
        self.page.wait_for_selector(".clip >> nth=5")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def cut(self, track="V1"):
        cut = library.load(self.folder / "cuts" / f"{library.timeline(self.folder)['version']}.json")
        return cut and sorted((c["start"], c["dur"], c["title"]) for c in cut["clips"] if c["track"] == track)

    def until(self, expected, track="V1"):
        """The page saves by itself a moment after each change."""
        for _ in range(100):
            if self.cut(track) == expected:
                return
            self.page.wait_for_timeout(50)
        self.assertEqual(self.cut(track), expected)

    def middle(self, n, track="V1"):
        b = self.page.locator(f".track[data-f={track}] .clip").nth(n).bounding_box()
        return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, b["width"]

    def test_edit_undo_comment_and_compare(self):
        page, before = self.page, hashlib.sha256(self.video.read_bytes()).digest()
        x, y, width = self.middle(1)
        page.mouse.click(x, y)
        page.keyboard.press("Shift+Delete")
        for track in ("V1", "A1"):    # the sound goes with the picture
            self.until([(0, 96, "One"), (96, 96, "Three")], track)
        page.keyboard.press("Control+z")
        self.until([(0, 96, "One"), (96, 96, "Two"), (192, 96, "Three")])
        # Drag the first clip past the end: it overwrites nothing and leaves a gap. The snapping finds the exact edge.
        # Zoom out first: near the edge of the window the timeline scrolls by itself.
        page.keyboard.press("-")
        page.wait_for_timeout(200)
        x, y, width = self.middle(0)
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + width * 3, y, steps=8)
        page.mouse.up()
        self.until([(96, 96, "Two"), (192, 96, "Three"), (288, 96, "One")])
        page.click("#original")
        page.keyboard.press("m")
        page.keyboard.type("Warmer here")
        page.keyboard.press("Enter")
        page.wait_for_selector(".comment >> text=Warmer here")
        c = library.comments(self.folder)[0]
        self.assertEqual((c["text"], c["block"]), ("Warmer here", "One"))
        self.new_version(c)
        self.assertEqual(before, hashlib.sha256(self.video.read_bytes()).digest())

    def new_version(self, c):
        page, two = self.page, self.dir / "b.mp4"
        make_video(two, [("yellow", 2), ("lime", 5), ("pink", 3)])
        add.new_version(self.folder, two, quiet, blocks((0, "One"), (2, "Two"), (7, "New")))
        library.answer(self.folder, c["id"], "Warmed it up")
        page.reload()
        page.wait_for_selector("#accept:visible")
        page.wait_for_timeout(600)
        page.keyboard.press("Shift+V")
        page.wait_for_selector("text=Watching the NEW version")
        page.wait_for_selector("text=What changed: Warmed it up")
        page.click("#accept")
        page.wait_for_selector("text=New version accepted.")
        self.assertEqual(library.timeline(self.folder)["file"], str(two))
        page.click("#revert")
        page.wait_for_selector("#accept:visible")
        self.assertEqual(library.timeline(self.folder)["file"], str(self.video))

    def test_speed_of_every_clip(self):
        self.page.click(".track[data-f=V1] .clip >> nth=0")
        self.page.keyboard.press("Control+a")
        self.page.click("#tab-clip")
        self.page.fill("#c-speed", "50")
        self.page.keyboard.press("Enter")
        for track in ("V1", "A1"):
            self.until([(0, 192, "One"), (192, 192, "Two"), (384, 192, "Three")], track)

    def test_a_short_fade_is_not_a_flash(self):
        self.page.click(".track[data-f=V1] .clip >> nth=1")
        self.page.click("#tab-clip")
        self.page.fill("#c-vi", "0.04")
        self.page.keyboard.press("Enter")
        for _ in range(100):
            clip = [c for c in (self.saved() or dict(clips=[]))["clips"] if c["title"] == "Two" and c["track"] == "V1"]
            if clip and clip[0]["fadeIn"]:
                break
            self.page.wait_for_timeout(50)
        self.assertEqual(clip[0]["fadeIn"], 10)

    def saved(self):
        return library.load(self.folder / "cuts" / f"{library.timeline(self.folder)['version']}.json")

    def test_the_next_comment_survives_the_answer(self):
        page = self.page
        page.route("**/comment", lambda route: (page.wait_for_timeout(500), route.continue_()))
        page.keyboard.press("m")
        page.keyboard.type("First")
        page.keyboard.press("Enter")
        page.fill("#text", "Second")
        page.wait_for_selector(".comment >> text=First")
        self.assertEqual(page.input_value("#text"), "Second")

    def test_the_last_change_survives_closing(self):
        page = self.page
        page.route("**/cut", lambda route: route.abort())    # a browser drops a big request while the page closes
        x, y, _ = self.middle(1)
        page.mouse.click(x, y)
        page.keyboard.press("Shift+Delete")
        page.wait_for_timeout(100)
        page.reload()
        page.unroute("**/cut")
        self.until([(0, 96, "One"), (96, 96, "Three")])

    def test_two_windows_and_one_comment(self):
        page = self.page
        page.keyboard.press("m")
        page.keyboard.type("Before")
        page.keyboard.press("Enter")
        page.click(".comment >> text=Edit")
        c = library.comments(self.folder)[0]
        library.comment(self.folder, dict(id=c["id"], text="Other window", version=c["version"], revision=c["revision"]))
        page.fill(".comment textarea", "Mine")
        page.keyboard.press("Enter")
        page.click("#notice >> text=Reload")
        page.wait_for_selector("text=It now says: «Other window»")
        self.assertEqual(page.input_value(".comment textarea"), "Mine")
        self.assertEqual(library.comments(self.folder)[0]["text"], "Other window")

    def test_words_are_in_the_page(self):
        text = self.page.inner_text("body")
        for word in ("Add video", "Show all", "Comment", "Back to the original"):
            self.assertIn(word, text)
        self.assertNotIn("undefined", json.dumps(text))


if __name__ == "__main__":
    unittest.main()
