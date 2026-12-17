"""Som do vídeo do GRIN, todo sintetizado. Lê eventos.json, grava som.wav."""
import sys, json, numpy as np, wave
from pathlib import Path
from scipy.signal import lfilter, butter, sosfilt, fftconvolve
P = Path(sys.argv[1]); SR = 48000
d = json.loads((P/"eventos.json").read_text("utf8")); N = int(d["dur"]*SR)
rng = np.random.default_rng(7); fx = np.zeros(N+SR*3); mus = np.zeros((N+SR*3, 2))
T = lambda s: np.arange(int(s*SR))/SR
def poe(b, t, x, v=1.0):
    i = int(t*SR); b[i:i+len(x)] += x[:len(b)-i]*v
def env(x, a=.004, f=.02):
    n, m = int(a*SR), int(f*SR); x = x.copy(); x[:n] *= np.linspace(0, 1, n); x[-m:] *= np.linspace(1, 0, m); return x
def nota(f, s, dec, h=(1, .35, .12)):
    t = T(s); return env(sum(a*np.sin(2*np.pi*f*(k+1)*t) for k, a in enumerate(h))*np.exp(-t/dec))
def banda(x, a, b): return sosfilt(butter(2, [a, b], "band", fs=SR, output="sos"), x)
def blip(c):
    f = 250*2**([0, 2, 4, 7, 9][c % 5]/12); t = T(.055); return env(np.tanh(1.6*np.sin(2*np.pi*f*t*(1-.5*t)))*np.exp(-t/.03), .004, .015)
def tecla(i): return env(banda(rng.standard_normal(int(.035*SR)), 1300+90*(i % 5), 4200)*np.exp(-T(.035)/.007), .001, .008)
def croac(s=.34, f0=62, f1=92):
    t = T(s); ph = np.cumsum(np.linspace(f0, f1, len(t)))/SR; pulso = np.exp(-(ph % 1)*7)-.14
    x = banda(pulso, 420, 800)*1.3+banda(pulso, 1150, 1900)*.8; return env(x*np.sin(np.pi*np.linspace(0, 1, len(t)))**.6, .01, .04)
def varre(s, a, b):
    t = T(s); f = np.geomspace(a, b, len(t)); return env(np.sin(2*np.pi*np.cumsum(f)/SR)*np.sin(np.pi*t/s), .01, .05)
def junto(*xs):
    n = max(int(t*SR)+len(x) for t, x in xs); y = np.zeros(n)
    for t, x in xs: poe(y, t, x)
    return y
K = {"acorda": (varre(.3, 260, 520), .16), "ribbit": (junto((0, croac(.2, 60, 80)), (.22, croac(.36, 72, 112))), 1.1), "sobe": (varre(.75, 180, 720), .10),
     "sino": (junto((0, nota(880, 1.2, .35)), (.13, nota(1318.5, 1.4, .45))), .17), "sino2": (junto((0, nota(659.3, .9, .3)), (.15, nota(880, 1.1, .35))), .15),
     "pop": (varre(.11, 330, 620), .2), "clique": (junto((0, tecla(1)), (.07, tecla(4))), .8),
     "cartucho": (junto((0, tecla(0)*1.2), (.02, nota(92, .3, .07, (1, .5))*1.2), (.16, nota(523.3, .5, .15)*.45), (.26, nota(784, .7, .2)*.45)), .5),
     "varre": (env(banda(rng.standard_normal(int(.6*SR)), 900, 5200)*np.sin(np.pi*T(.6)/.6)**2, .02, .05), .22), "rec": (nota(587, .35, .12), .2),
     "lingua": (varre(.16, 900, 300), .22), "glup": (varre(.16, 300, 120), .5)}
for t, k, v in d["ev"]:
    if k == "blip": poe(fx, t, blip(v), .1)
    elif k == "tecla": poe(fx, t, tecla(v), .42)
    else: x, g = K[k]; poe(fx, t, x, g)
# trilha: 88 bpm, arpejo macio, baixo e chocalho leve
b = 60/88; hz = lambda m: 440*2**((m-69)/12)
AC = [(41, [60, 64, 67, 69]), (45, [60, 64, 67, 71]), (38, [60, 62, 65, 69]), (43, [59, 62, 65, 69])]
t0, i = 4.4, 0
while t0 < d["dur"]-5:
    bx, ac = AC[i % 4]; cheio = 16 < t0 < 52
    poe(mus, t0, np.repeat(nota(hz(bx), b*1.7, .5, (1, .25))[:, None], 2, 1), .20); poe(mus, t0+2.5*b, np.repeat(nota(hz(bx+12), b, .25, (1, .2))[:, None], 2, 1), .10)
    for j in range(8):
        x = nota(hz(ac[[0, 2, 1, 3, 2, 1, 3, 2][j]]+(12 if (i//4) % 2 and j % 4 == 3 else 0)), .8, .22, (1, .18, .05)); pan = .5+.28*np.sin(j*1.3+i)
        poe(mus, t0+j*b/2+(.02 if j % 2 else 0), np.c_[x*(1-pan), x*pan], .15)
        if cheio and j % 2: poe(mus, t0+j*b/2+.02, np.repeat((env(banda(rng.standard_normal(int(.05*SR)), 5000, 11000)*np.exp(-T(.05)/.013)))[:, None], 2, 1), .035)
    if cheio:
        for j in (0, 4): poe(mus, t0+j*b/2, np.repeat(env(np.sin(2*np.pi*np.cumsum(45+70*np.exp(-T(.22)/.03))/SR)*np.exp(-T(.22)/.08))[:, None], 2, 1), .22)
    t0 += 4*b; i += 1
m = [60, 64, 67, 72]
for j, n in enumerate(m): poe(mus, t0+j*.16, np.repeat(nota(hz(n), 2.6, .9)[:, None], 2, 1), .10)
poe(mus, t0, np.repeat(nota(hz(36), 2.6, .9, (1, .3))[:, None], 2, 1), .2)
# sala curta + música abaixa sob a fala
ir = rng.standard_normal((int(.5*SR), 2))*np.exp(-T(.5)/.11)[:, None]; ir /= np.sqrt((ir**2).sum(0))
efe = np.repeat(fx[:, None], 2, 1); efe += .10*np.stack([fftconvolve(fx, ir[:, c])[:len(fx)] for c in (0, 1)], 1)
mus += .14*np.stack([fftconvolve(mus[:, c], ir[:, c])[:len(mus)] for c in (0, 1)], 1)
nivel = lfilter([1/(.12*SR)], [1, -(1-1/(.12*SR))], np.abs(fx)); mus *= (1-.35*np.clip(nivel/.03, 0, 1))[:, None]
y = (efe+mus)[:N]; y[-int(.6*SR):] *= np.linspace(1, 0, int(.6*SR))[:, None]; y *= .8/np.abs(y).max()
with wave.open(str(P/"som.wav"), "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype("<i2").tobytes())
