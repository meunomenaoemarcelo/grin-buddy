"""Som discreto dos vídeos de versão: só os efeitos do motor (../som.py), sem trilha.

Uso: python som_efeitos.py <pasta>  (lê <pasta>/eventos.json, grava <pasta>/som.wav)
Os efeitos são os mesmos de ../som.py. A música e o ducking ficaram de fora.
O nível final fica perto de -25 LUFS, com pico em cerca de -7 dBFS (pico = 0,45).
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

P = Path(sys.argv[1])
SR = 48000
d = json.loads((P / "eventos.json").read_text("utf8"))
N = int(d["dur"] * SR)
rng = np.random.default_rng(7)
fx = np.zeros(N + SR * 3)


def T(s):
    return np.arange(int(s * SR)) / SR


def poe(b, t, x, v=1.0):
    i = int(t * SR)
    b[i:i + len(x)] += x[:len(b) - i] * v


def env(x, a=.004, f=.02):
    n, m = int(a * SR), int(f * SR)
    x = x.copy()
    x[:n] *= np.linspace(0, 1, n)
    x[-m:] *= np.linspace(1, 0, m)
    return x


def nota(f, s, dec, h=(1, .35, .12)):
    t = T(s)
    return env(sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(h)) * np.exp(-t / dec))


def banda(x, a, b):
    return sosfilt(butter(2, [a, b], "band", fs=SR, output="sos"), x)


def blip(c):
    f = 250 * 2 ** ([0, 2, 4, 7, 9][c % 5] / 12)
    t = T(.055)
    return env(np.tanh(1.6 * np.sin(2 * np.pi * f * t * (1 - .5 * t))) * np.exp(-t / .03), .004, .015)


def tecla(i):
    return env(banda(rng.standard_normal(int(.035 * SR)), 1300 + 90 * (i % 5), 4200) * np.exp(-T(.035) / .007), .001, .008)


def croac(s=.34, f0=62, f1=92):
    t = T(s)
    ph = np.cumsum(np.linspace(f0, f1, len(t))) / SR
    pulso = np.exp(-(ph % 1) * 7) - .14
    x = banda(pulso, 420, 800) * 1.3 + banda(pulso, 1150, 1900) * .8
    return env(x * np.sin(np.pi * np.linspace(0, 1, len(t))) ** .6, .01, .04)


def varre(s, a, b):
    t = T(s)
    f = np.geomspace(a, b, len(t))
    return env(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / s), .01, .05)


def junto(*xs):
    n = max(int(t * SR) + len(x) for t, x in xs)
    y = np.zeros(n)
    for t, x in xs:
        poe(y, t, x)
    return y


K = {"acorda": (varre(.3, 260, 520), .16),
     "ribbit": (junto((0, croac(.2, 60, 80)), (.22, croac(.36, 72, 112))), 1.1),
     "sobe": (varre(.75, 180, 720), .10),
     "sino": (junto((0, nota(880, 1.2, .35)), (.13, nota(1318.5, 1.4, .45))), .17),
     "sino2": (junto((0, nota(659.3, .9, .3)), (.15, nota(880, 1.1, .35))), .15),
     "pop": (varre(.11, 330, 620), .2),
     "clique": (junto((0, tecla(1)), (.07, tecla(4))), .8),
     "rec": (nota(587, .35, .12), .2),
     "lingua": (varre(.16, 900, 300), .22),
     "glup": (varre(.16, 300, 120), .5)}

for t, k, v in d["ev"]:
    if k == "blip":
        poe(fx, t, blip(v), .1)
    elif k == "tecla":
        poe(fx, t, tecla(v), .42)
    else:
        x, ganho = K[k]
        poe(fx, t, x, ganho)

# Mesma sala curta do motor, sem trilha e sem ducking.
ir = rng.standard_normal((int(.5 * SR), 2)) * np.exp(-T(.5) / .11)[:, None]
ir /= np.sqrt((ir ** 2).sum(0))
efe = np.repeat(fx[:, None], 2, 1)
efe += .10 * np.stack([fftconvolve(fx, ir[:, c])[:len(fx)] for c in (0, 1)], 1)
y = efe[:N]
y[-int(.6 * SR):] *= np.linspace(1, 0, int(.6 * SR))[:, None]
# Pico em cerca de -7 dBFS: com só efeitos curtos isso fica discreto. validar.py mede LUFS e true peak.
y *= float(d.get("pico", .45)) / max(np.abs(y).max(), 1e-9)
with wave.open(str(P / "som.wav"), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((y * 32767).astype("<i2").tobytes())
