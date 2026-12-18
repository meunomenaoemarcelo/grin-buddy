"""Portable player tests. GRIN_BROWSER_TEST=1 enables the optional local browser pass."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from grin import review, safety, store


class Vision(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        config = patch.dict(os.environ, GRIN_HOME=str(self.root / "home"))
        config.start()
        self.addCleanup(config.stop)
        store.configure(language="pt")
        self.clip = self.root / "Demo.webm"

    def test_bookmarks_are_per_clip_version(self):
        self.clip.touch()
        with patch.object(review, "probe", return_value={}):
            first = review.Review(self.clip)
            first.bookmark({"t": 3.5})
            self.assertEqual(review.Review(self.clip).describe()["resume"], 3.5)
            self.clip.write_bytes(b"other version")
            self.assertEqual(review.Review(self.clip).describe()["resume"], 0)
            with self.assertRaises(ValueError):
                first.bookmark(dict(t=-1))

    def test_drawing_and_range(self):
        data = dict(t=0, end=1.3, text="test", drawing=dict(kind="region", points=[[0, .3], [.5, .6]], at=.5))
        self.assertEqual(review._note(data)["drawing"], data["drawing"])
        for change in (dict(end=-1), dict(drawing=dict(kind="point", points=[[1.1, 0]])),
                       dict(drawing=dict(kind="pen", points=[[0, 0]] * 513))):
            with self.assertRaises(ValueError):
                review._note(data | change)

    @unittest.skipUnless(os.environ.get("GRIN_BROWSER_TEST"), "opt-in local Playwright smoke test")
    def test_player(self):
        from playwright.sync_api import sync_playwright, expect
        subprocess.run([safety.find_program("ffmpeg"), "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=240x320:r=12:d=10", "-c:v", "libvpx", str(self.clip)], check=True, timeout=30)
        server = review.serve(self.clip, open_browser=False)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel=os.environ.get("GRIN_CHANNEL", "chrome"))
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script("""
              window.requests = []
              const fake = () => {
                const canvas = document.createElement('canvas')
                canvas.width = 240
                canvas.height = 160
                const ctx = canvas.getContext('2d')
                setInterval(() => ctx.fillRect(1, 1, 30, 30), 100)
                return canvas.captureStream(10)
              }
              navigator.mediaDevices.getDisplayMedia = async () => { requests.push('screen'); return fake() }
              navigator.mediaDevices.getUserMedia = async options => {
                requests.push(options.video ? 'camera' : 'mic')
                return fake()
              }
            """)
            page.goto(server.url)
            expect(page.locator("#video")).to_have_js_property("videoWidth", 240)
            self.assertTrue(page.locator("#speech button").count())
            expect(page.locator("#video")).to_have_js_property("readyState", 4)
            expect(page.locator("#record")).to_be_in_viewport(ratio=1)
            expect(page.locator("#typed")).to_be_in_viewport(ratio=1)
            if os.getenv("GRIN_PLAYER_SHOT"):
                page.screenshot(path=Path(os.environ["GRIN_PLAYER_SHOT"]).with_name("vision-start.png"))
            page.click("#typed")
            page.wait_for_selector("#tools")
            page.eval_on_selector("#video", "v => { v.pause(); v.currentTime = 2 }")
            page.click("#in")
            page.eval_on_selector("#video", "v => v.currentTime = 3")
            page.click("#out")
            for tool in ("region", "point", "pen"):
                page.click(f'[data-tool="{tool}"]')
                box = page.locator("#ink").bounding_box()
                self.assertAlmostEqual(box["width"] / box["height"], .75, delta=.01)
                page.mouse.move(box["x"] + .25 * box["width"], box["y"] + .3 * box["height"])
                page.mouse.down()
                page.mouse.move(box["x"] + .85 * box["width"], box["y"] + .7 * box["height"], steps=8)
                page.mouse.up()
                page.fill("#note", {"region": "Rever a cor deste trecho", "point": "Ajustar a luz",
                                    "pen": "Cortar mais cedo"}[tool])
                page.press("#note", "Enter")
            self.assertEqual(page.evaluate("requests"), [])
            expect(page.locator("#stop")).to_be_in_viewport(ratio=1)
            expect(page.locator("#note")).to_be_in_viewport(ratio=1)
            page.keyboard.press("Shift+s")
            page.wait_for_selector("#save")
            page.click("#save")
            page.wait_for_selector("#saved")
            page.click("#notes li:first-child .time")
            expect(page.locator("#video")).to_have_js_property("currentTime", 3)
            if os.getenv("GRIN_PLAYER_SHOT"):
                page.screenshot(path=os.environ["GRIN_PLAYER_SHOT"], full_page=True, mask=[page.locator("#folder")])
            notes = review.latest()["notes"]
            self.assertEqual((notes[0]["t"], notes[0]["end"]), (2, 3))
            self.assertEqual([n["drawing"]["kind"] for n in notes], ["region", "point", "pen"])
            for note in notes:
                x, y = note["drawing"]["points"][0]
                self.assertAlmostEqual(x, .25, delta=.01)
                self.assertAlmostEqual(y, .3, delta=.01)
            page.reload()
            page.wait_for_selector("#resume")
            page.click("#resume")
            expect(page.locator("#video")).to_have_js_property("currentTime", 3)
            page.locator("#capture button:visible").first.click()
            self.assertEqual(page.evaluate("requests"), [])
            page.locator("#capture button:visible").nth(1).click()
            page.locator("#capture video").wait_for(state="visible")
            page.locator("#capture button:visible").first.click()
            expect(page.locator("#capture [role=timer]")).to_be_visible()
            page.wait_for_timeout(750)
            page.locator("#capture button:visible").first.click()
            expect(page.locator("#capture a")).to_be_visible()
            self.assertEqual(page.evaluate("requests"), ["camera", "screen"])
            with page.expect_download() as download:
                page.locator("#capture a").click()
            self.assertGreater(download.value.path().stat().st_size, 0)
            page.add_init_script("window.pywebview = {}")
            page.reload()
            expect(page.locator("#capture")).to_contain_text("Abrir no navegador")
            expect(page.locator("#capture button")).to_have_count(0)
            self.assertEqual(errors, [])
            browser.close()
