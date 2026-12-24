"""The Timeline page with a real mouse and keyboard, in Chrome without a window.
Runs only with playwright, Chrome and ffmpeg installed: pip install playwright."""
import hashlib
import json
import unittest

from grin.timeline import add, cuts, library, server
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
        self.address = page.page("x")
        self.page.goto(self.address)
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

    def test_the_last_change_survives_a_slow_request(self):
        page, first = self.page, []

        def hold(route):
            if first:
                return route.abort()
            first.append(route)
        page.route("**/cut", hold)
        page.evaluate("change(() => onTrack('V1')[0].db = -6)")
        while not first:
            page.wait_for_timeout(50)
        page.evaluate("change(() => onTrack('V1')[1].db = -9)")
        body = json.loads(first[0].request.post_data)
        cuts.save(self.folder, body)    # it reaches the server, but the page closes before the answer
        page.goto("about:blank")
        page.unroute("**/cut")
        page.goto(self.address)
        self.levels([-6, -9, 0])

    def test_two_windows_and_one_cut(self):
        page = self.page
        page.route("**/cut", lambda route: route.abort())
        page.evaluate("change(() => onTrack('V1')[0].db = -6)")
        cut = cuts.load(self.folder, library.timeline(self.folder))
        cut["clips"][0]["db"] = -12
        cuts.save(self.folder, dict(cut, version=library.timeline(self.folder)["version"]))
        page.goto("about:blank")
        page.unroute("**/cut")
        page.goto(self.address)
        page.wait_for_selector("#offer >> text=Recover")
        # Working on without deciding does not lose it, not even with another copy on the way out.
        page.evaluate("change(() => onTrack('V1')[1].db = -3)")
        self.levels([-12, -3, 0])
        page.goto("about:blank")
        page.goto(self.address)
        page.click("#offer >> text=Recover")
        self.levels([-6, 0, 0])

    def test_a_copy_set_aside_only_goes_when_it_is_safe(self):
        page = self.page
        page.evaluate("""() => { const c = db => { const k = JSON.parse(JSON.stringify(tl.cut)); k.clips.forEach(x => x.db = db); return k; };
            for (let i = 1; i < 8; i++) setAside(tl, [...aside(tl), { id: "c" + i, ...c(-i) }]); offerCut(tl);
            setAside(tl, [...aside(tl), { id: "late", ...c(-20) }]); }""")
        kept = "aside(tl).map(x => x.id).join()"
        page.click("#offer >> text=Discard")    # it was showing c7; another window added one more
        self.assertEqual(page.evaluate(kept), "c1,c2,c3,c4,c5,c6,late")
        held = []
        page.route("**/cut", lambda route: held.append(route))
        page.evaluate("change(() => onTrack('V1')[0].db = -30)")
        while not held:
            page.wait_for_timeout(50)
        page.click("#offer >> text=Recover")
        held[0].continue_()    # the answer to the earlier change says nothing about the recovered cut
        while len(held) < 2:
            page.wait_for_timeout(50)
        self.assertIn("late", page.evaluate(kept))
        held[1].continue_()
        self.levels([-20, -20, -20])
        page.wait_for_timeout(300)
        self.assertEqual(page.evaluate(kept), "c1,c2,c3,c4,c5,c6")

    def levels(self, wanted):
        for _ in range(100):
            clips = [c for c in (self.saved() or dict(clips=[]))["clips"] if c["track"] == "V1"]
            got = [c["db"] for c in sorted(clips, key=lambda c: c["start"])]
            if got == wanted:
                return
            self.page.wait_for_timeout(50)
        self.fail(f"levels {got}")

    def test_writing_while_an_edit_is_sent(self):
        page = self.page
        page.keyboard.press("m")
        page.keyboard.type("Before")
        page.keyboard.press("Enter")
        page.click(".comment >> text=Edit")
        page.route("**/comment", lambda route: (page.wait_for_timeout(500), route.continue_()))
        page.fill(".comment textarea", "Sent")
        page.keyboard.press("Enter")
        page.fill(".comment textarea", "Sent and more")
        for _ in range(100):
            if library.comments(self.folder)[0]["text"] == "Sent":
                break
            page.wait_for_timeout(50)
        page.wait_for_timeout(300)
        self.assertEqual(page.input_value(".comment textarea"), "Sent and more")
        page.focus(".comment textarea")
        page.keyboard.press("Enter")
        page.wait_for_selector(".comment .txt >> text=Sent and more")

    def test_speed_with_the_sound_cut_elsewhere(self):
        page = self.page
        page.evaluate("change(() => split(onTrack('A1')[0], 48, new Map()))")
        page.evaluate("setSpeed(seq().clips, .5)")
        self.until([(0, 192, "One"), (192, 192, "Two"), (384, 192, "Three")])
        self.until([(0, 96, "One"), (96, 96, "One"), (192, 192, "Two"), (384, 192, "Three")], "A1")
        page.evaluate("setSpeed(seq().clips, 1)")
        self.until([(0, 96, "One"), (96, 96, "Two"), (192, 96, "Three")])
        self.until([(0, 48, "One"), (48, 48, "One"), (96, 96, "Two"), (192, 96, "Three")], "A1")

    def test_speed_with_an_odd_piece_and_many_clips(self):
        page = self.page
        page.evaluate("change(() => split(onTrack('A1')[0], 47, new Map()))")
        page.evaluate("setSpeed(seq().clips, 2)")
        self.until([(0, 48, "One"), (48, 48, "Two"), (96, 48, "Three")])
        self.until([(0, 24, "One"), (24, 24, "One"), (48, 48, "Two"), (96, 48, "Three")], "A1")
        took = page.evaluate("""() => {
            const c = seq().clips[0]; tl.cut.clips = Array.from({ length: 2000 }, (_, i) =>
                ({ ...c, id: "n" + i, track: i % 2 ? "V1" : "A1", start: (i >> 1) * 4, dur: 4, source: 0, speed: 1, group: "" }));
            const old = seq().clips.map(c => ({ c, a: c.start, b: endOf(c), dur: 8, k: 2 })).sort((x, y) => x.a - y.a);
            const now = performance.now(); moveAlong(old, stretch(old)); return performance.now() - now; }""")
        self.assertLess(took, 1000)

    def test_a_draft_of_another_window_stays(self):
        page = self.page
        for name in ("One", "Two"):
            page.keyboard.press("m")
            page.keyboard.type(name)
            page.keyboard.press("Enter")
            page.wait_for_selector(f".comment .txt >> text={name}")
        page.evaluate("localStorage.setItem('editing:x', 'draft of the other window')")
        page.click(".comment >> text=Resolved >> nth=0")
        page.wait_for_selector(".comment.resolved")
        self.assertEqual(page.evaluate("localStorage.getItem('editing:x')"), "draft of the other window")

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
