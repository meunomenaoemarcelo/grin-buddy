# PyInstaller build of grin.exe for Windows: pyinstaller packaging/grin.spec
import os
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = os.path.dirname(SPECPATH)
datas = [(os.path.join(ROOT, "grin", "web"), "grin/web"), (os.path.join(ROOT, "grin", "resolve"), "grin/resolve")]
datas += collect_data_files("faster_whisper")
# The Blender and OBS bridges run inside those apps' own Python, which cannot read the frozen modules.
# Ship GRIN's source next to them so `grin apps --blender` / `--obs` point to files that exist.
for folder, _, files in os.walk(os.path.join(ROOT, "grin")):
    if "__pycache__" not in folder:
        rel = os.path.relpath(folder, ROOT)
        datas += [(os.path.join(folder, f), rel) for f in files if f.endswith(".py")]
binaries = collect_dynamic_libs("ctranslate2")

a = Analysis([os.path.join(ROOT, 'grin', '__main__.py')], pathex=[ROOT], datas=datas, binaries=binaries,
             hiddenimports=["grin.ui", "grin.ui.rows", "grin.ui.actions", "grin.ui.mouse", "grin.ui.drawing", "grin.mcp", "grin.run",
                            "grin.timeline.command", "grin.timeline.server", "grin.timeline.notes", "faster_whisper"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="grin", console=True, hide_console='hide-early', icon=None)
coll = COLLECT(exe, a.binaries, a.datas, name="GRIN")
