"""Render both languages with Chrome, the public GRIN sound engine and ffmpeg."""
import base64
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

P = Path(__file__).resolve().parent
sys.path.insert(0, str(P.parents[1]))
from grin.i18n import LANGUAGES, RELEASE_VIDEO, WORDS, WEB

FPS = 30
data = json.loads((P / "eventos.json").read_text("utf8"))
starts = [s[0] for s in data["scenes"]] + [data["dur"]]
if starts[0] != 0 or any(b-a < 1.6 for a, b in zip(starts, starts[1:])):
    raise ValueError("Allow 0.8 s each for transition and hold")


def render(page, index, lang, tmp):
    words = {k: v[index] for k, v in (WORDS | {"local": WEB["local"]} | RELEASE_VIDEO).items()}
    page.evaluate("args=>{[words,data]=args}", [words, data])
    sounds = list(data["ev"])
    for start, _, _, key in data["scenes"]:
        for i, c in enumerate(words[key].replace("*", "")):
            if i % 2 == 0 and c.isalnum():
                sounds.append([start + .4 + i/30, "blip", ord(c)])
    (tmp / "eventos.json").write_text(json.dumps(dict(data, ev=sounds)), "utf8")
    subprocess.run([sys.executable, P / "som.py", tmp], check=True)
    name = P.parent / "media" / f"grin-{data['tag']}-{lang}"
    command = ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg",
               "-framerate", str(FPS), "-i", "-", "-i", tmp / "som.wav",
               "-vf", "scale=720:1280:in_range=pc:out_range=tv:out_color_matrix=bt709",
               "-threads", "4", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(name)+".mp4"]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ff:
        for i in range(round(data["dur"]*FPS)):
            frame = base64.b64decode(page.evaluate("t=>foto(t)", i/FPS))
            ff.stdin.write(frame)
            if i == round(data["poster"]*FPS):
                Path(str(name)+".jpg").write_bytes(frame)
    if ff.returncode:
        raise RuntimeError(ff.returncode)


with TemporaryDirectory() as tmp, sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", args=["--allow-file-access-from-files"])
    page = browser.new_page()
    page.goto((P / "cena.html").as_uri())
    page.evaluate("async()=>{for(const n of [400,700]) await document.fonts.load(n+' 32px CM')}")
    for index, lang in enumerate(LANGUAGES):
        render(page, index, lang, Path(tmp))
    browser.close()
