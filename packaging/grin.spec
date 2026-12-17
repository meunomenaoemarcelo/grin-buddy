# PyInstaller build of grin.exe for Windows: pyinstaller packaging/grin.spec
import os
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = os.path.dirname(SPECPATH)
datas = [(os.path.join(ROOT, "grin", "web"), "grin/web"), (os.path.join(ROOT, "grin", "resolve"), "grin/resolve")]
datas += collect_data_files("faster_whisper")
binaries = collect_dynamic_libs("ctranslate2")

a = Analysis([os.path.join(ROOT, 'grin', '__main__.py')], pathex=[ROOT], datas=datas, binaries=binaries,
             hiddenimports=["grin.ui", "grin.mcp", "grin.run", "faster_whisper"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="grin", console=True, hide_console='hide-early', icon=None)
coll = COLLECT(exe, a.binaries, a.datas, name="GRIN")
