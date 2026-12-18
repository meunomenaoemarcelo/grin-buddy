# PyInstaller build of grin.exe for Windows: pyinstaller packaging/grin.spec
import os
from hashlib import sha256
from importlib.metadata import distribution
from importlib.util import find_spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = os.path.dirname(SPECPATH)
datas = [(os.path.join(ROOT, "grin", "web"), "grin/web"), (os.path.join(ROOT, "grin", "resolve"), "grin/resolve")]
datas += collect_data_files("faster_whisper")
datas += [(os.path.join(ROOT, "grin", "panels"), "grin/panels")]
player = ["webview", "webview.platforms.winforms", "webview.platforms.edgechromium"] if find_spec("webview") else []
# Explicit local builds only. Never silently include a GPL binary in a release.
if os.environ.get("GRIN_BUNDLE_FFMPEG") == "1":
    dist = distribution("imageio-ffmpeg")
    src = Path(dist.locate_file("imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe"))
    if sha256(src.read_bytes()).hexdigest() != "3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec":
        raise ValueError("Unexpected FFmpeg executable. Check packaging/requirements-ffmpeg.txt.")
    datas.append((str(src), "."))
# The Blender and OBS bridges run inside those apps' own Python, which cannot read the frozen modules.
# Ship GRIN's source next to them so `grin apps --blender` / `--obs` point to files that exist.
for folder, _, files in os.walk(os.path.join(ROOT, "grin")):
    if "__pycache__" not in folder:
        rel = os.path.relpath(folder, ROOT)
        datas += [(os.path.join(folder, f), rel) for f in files if f.endswith(".py")]
binaries = collect_dynamic_libs("ctranslate2")

a = Analysis([os.path.join(ROOT, 'grin', '__main__.py')], pathex=[ROOT], datas=datas, binaries=binaries,
             # The notes screen loads the tour and marker backends via importlib on demand.
             hiddenimports=["grin.ui", "grin.ui.rows", "grin.ui.actions", "grin.ui.mouse", "grin.ui.drawing",
                            "grin.ui.notes", "grin.history", "grin.onboarding", "grin.premiere", "grin.resolve_native",
                            "grin.player", "grin.panel_premiere", "grin.panel_resolve", "grin.ui.home", "grin.ui.shell",
                            "grin.preflight", "grin.ui.preflight", "grin.mcp", "grin.run", "faster_whisper"] + player)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="grin", console=True, hide_console='hide-early', icon=None)
coll = COLLECT(exe, a.binaries, a.datas, name="GRIN")
