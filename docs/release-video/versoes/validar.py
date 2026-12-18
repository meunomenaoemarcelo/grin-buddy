"""Confere os vídeos de versão já renderizados.

Uso, da raiz do repositório:
    python docs/release-video/versoes/validar.py v0.1.0 v0.1.1 ...
    python docs/release-video/versoes/validar.py --todas

Para cada docs/media/grin-<tag>-<en|pt>.mp4 mede: tamanho, fps, duração, áudio,
LUFS integrado e true peak (ebur128), trechos pretos (blackdetect), imagem parada
longa (freezedetect) e o maior salto de brilho entre quadros (flash). Grava uma
folha de contato (um quadro a cada 2 s) em versoes/conferencia/ e um resumo em
versoes/conferencia/relatorio.json. Não altera os vídeos.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

P = Path(__file__).resolve().parent
MEDIA = P.parent.parent / "media"
OUT = P / "conferencia"
TODAS = ("v0.1.0", "v0.1.1", "v0.1.2", "v0.2.1", "v0.2.2", "v0.3.0.dev1")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace")


def probe(f):
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)])
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = [s for s in d["streams"] if s["codec_type"] == "audio"]
    num, den = map(int, v["r_frame_rate"].split("/"))
    return dict(w=v["width"], h=v["height"], fps=num / den, dur=float(d["format"]["duration"]), audio=bool(a))


def loudness(f):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af", "ebur128=peak=true",
               "-f", "null", "-"]).stderr
    tail = err[err.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", tail)
    tp = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    return float(i.group(1)), float(tp.group(1))


def detect(f):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vf",
               "blackdetect=d=0.25:pix_th=0.10,freezedetect=n=-60dB:d=4", "-an", "-f", "null", "-"]).stderr
    black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)
    freeze = re.findall(r"freeze_start: ([\d.]+)", err)
    return [list(map(float, b)) for b in black], [float(x) for x in freeze]


def flashes(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", "scale=90:160,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 160, 90).astype(np.float32)
    mean = fr.mean((1, 2))
    step = np.abs(np.diff(mean))
    # Diferença por pixel entre quadros vizinhos: pega troca brusca de área grande.
    area = np.abs(np.diff(fr, axis=0)).mean((1, 2))
    return float(step.max()), float(area.max()), int(area.argmax() + 1)


def folha(f, tag, lang):
    OUT.mkdir(exist_ok=True)
    out = OUT / f"folha-{tag}-{lang}.png"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf",
         "fps=1/2,scale=240:-1,tile=6x4:padding=6:color=0x202020", "-frames:v", "1", str(out)])
    return out.name


def main(tags):
    rel = {}
    falhas = []
    for tag in tags:
        for lang in ("en", "pt"):
            f = MEDIA / f"grin-{tag}-{lang}.mp4"
            if not f.exists():
                falhas.append(f"{f.name}: não existe")
                continue
            info = probe(f)
            lufs, tp = loudness(f)
            black, freeze = detect(f)
            luma, area, quadro = flashes(f)
            r = dict(info, lufs=lufs, true_peak=tp, black=black, freeze=freeze,
                     maior_salto_luma=round(luma, 2), maior_troca_area=round(area, 2), quadro_troca=quadro,
                     poster=(MEDIA / f"grin-{tag}-{lang}.jpg").exists(), folha=folha(f, tag, lang))
            rel[f.name] = r
            erros = []
            if (r["w"], r["h"]) != (720, 1280):
                erros.append("tamanho")
            if round(r["fps"]) != 30:
                erros.append("fps")
            if not 30 <= r["dur"] <= 45.2:
                erros.append("duração")
            if not r["audio"]:
                erros.append("sem áudio")
            if tp > -1:
                erros.append("true peak")
            if black:
                erros.append("preto")
            if luma > 10:
                erros.append("salto de brilho")
            if not r["poster"]:
                erros.append("sem pôster")
            if erros:
                falhas.append(f"{f.name}: " + ", ".join(erros))
            print(f"{f.name}: {r['w']}x{r['h']} {r['fps']:.0f}fps {r['dur']:.2f}s "
                  f"{lufs} LUFS TP {tp} dBFS salto {luma:.2f} área {area:.2f}@{quadro} "
                  f"preto {len(black)} parado>4s {len(freeze)} {'OK' if not erros else erros}", flush=True)
    OUT.mkdir(exist_ok=True)
    (OUT / "relatorio.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), "utf8")
    if falhas:
        raise SystemExit("\n".join(falhas))


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    main(TODAS if args == ["--todas"] else args)
