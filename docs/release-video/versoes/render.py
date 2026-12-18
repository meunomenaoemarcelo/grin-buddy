"""Renderiza os vídeos de versão do GRIN em inglês e português.

Uso, da raiz do repositório:
    python docs/release-video/versoes/render.py v0.1.0 v0.1.1 ...
    python docs/release-video/versoes/render.py --todas

Lê versoes/<tag>.json e versoes/comum.json. Reaproveita ../cena.html sem editá-lo
e injeta versoes/cenas.js. Som: versoes/som_efeitos.py (efeitos do motor, sem música).
Grava só docs/media/grin-<tag>-<en|pt>.mp4 e .jpg. Não toca no motor da v0.2.0
nem em grin/i18n.py.
"""
import base64
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

P = Path(__file__).resolve().parent
MOTOR = P.parent
MEDIA = MOTOR.parent / "media"
FPS = 30
LANGS = ("en", "pt")
TODAS = ("v0.1.0", "v0.1.1", "v0.1.2", "v0.2.1", "v0.2.2", "v0.3.0.dev1")
FONTE = Path("C:/Windows/Fonts/CascadiaMono.ttf")


def carregar(tag):
    data = json.loads((P / f"{tag}.json").read_text("utf8"))
    comum = json.loads((P / "comum.json").read_text("utf8"))
    data["words"] = {k: v for k, v in (comum | data["words"]).items() if not k.startswith("_")}
    if data["tag"] != tag:
        raise ValueError(f"{tag}: tag interna {data['tag']}")
    if not 30 <= data["dur"] <= 45:
        raise ValueError(f"{tag}: duração {data['dur']} fora de 30–45 s")
    starts = [s["at"] for s in data["scenes"]] + [data["dur"]]
    if starts[0] != 0 or any(b - a < 1.6 for a, b in zip(starts, starts[1:])):
        raise ValueError(f"{tag}: cada cena precisa de 0,8 s de transição e 0,8 s parada")
    poster = data["poster"]
    if any(0 < poster - s < .9 for s in starts[1:-1]):
        raise ValueError(f"{tag}: pôster dentro de uma transição")
    for k, v in data["words"].items():
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) and x for x in v)):
            raise ValueError(f"{tag}: chave {k} precisa de [en, pt]")
    return data


def sons(data, words):
    ev = list(data["ev"])
    for sc in data["scenes"]:
        cap = words[sc["cap"][1:]] if sc["cap"].startswith("@") else sc["cap"]
        # Blips da fala do sapo: um a cada três letras, para não cansar.
        for i, c in enumerate(cap.replace("*", "").replace("|", " ")):
            if i % 3 == 0 and c.isalnum():
                ev.append([sc["at"] + .4 + i / 30, "blip", ord(c)])
        for r in sc.get("rows", []):
            if "typ" in r:
                s = words[r["typ"][1:]] if r["typ"].startswith("@") else r["typ"]
                a, cps = r.get("at2", [r.get("at", 0), 16])
                for i in range(1, len(s) + 1, 2):
                    ev.append([sc["at"] + a + i / cps, "tecla", i])
    return [e for e in ev if e[0] < data["dur"] - .7]


def render(page, data, index, lang, tmp):
    words = {k: v[index] for k, v in data["words"].items()}
    page.evaluate("args=>{[words,data]=args}", [words, {k: v for k, v in data.items() if k != "words"}])
    (tmp / "eventos.json").write_text(json.dumps({"dur": data["dur"], "pico": data.get("pico", .45),
                                                  "ev": sons(data, words)}), "utf8")
    subprocess.run([sys.executable, P / "som_efeitos.py", tmp], check=True)
    name = MEDIA / f"grin-{data['tag']}-{lang}"
    video = tmp / "video.mp4"
    command = ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg",
               "-framerate", str(FPS), "-i", "-", "-i", tmp / "som.wav",
               "-vf", "scale=720:1280:in_range=pc:out_range=tv:out_color_matrix=bt709",
               "-threads", "4", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(video)]
    poster = None
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ff:
        for i in range(round(data["dur"] * FPS)):
            frame = base64.b64decode(page.evaluate("t=>fotoV(t)", i / FPS))
            ff.stdin.write(frame)
            if i == round(data["poster"] * FPS):
                poster = frame
    if ff.returncode:
        raise RuntimeError(f"ffmpeg saiu com {ff.returncode}")
    # Só troca os arquivos em docs/media quando o render inteiro deu certo.
    Path(str(name) + ".jpg").write_bytes(poster)
    shutil.move(video, str(name) + ".mp4")
    print("ok", name.name, flush=True)


def main(tags):
    if not FONTE.exists():
        raise SystemExit("Falta a fonte Cascadia Mono em C:/Windows/Fonts")
    versoes = [carregar(t) for t in tags]
    with TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--allow-file-access-from-files"])
        page = browser.new_page()
        page.goto((MOTOR / "cena.html").as_uri())
        page.add_script_tag(path=str(P / "cenas.js"))
        page.evaluate("async()=>{for(const n of [400,700]) await document.fonts.load(n+' 32px CM')}")
        if not page.evaluate("document.fonts.check('700 32px CM')"):
            raise SystemExit("O Chrome não carregou a Cascadia Mono")
        for data in versoes:
            for index, lang in enumerate(LANGS):
                render(page, data, index, lang, Path(tmp))
        browser.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    main(TODAS if args == ["--todas"] else args)
