# GRIN desktop · 0.3.0.dev1

## Português

**Teste local no Windows.** Mantenha `grin.exe` e a pasta `_internal` juntos. Abra o executável. A versão portátil local com os componentes opcionais inclui Python, a biblioteca de voz e o FFmpeg. O perfil do GRIN fica em `%LOCALAPPDATA%\GRIN`. Levar o aplicativo a outro computador não transfere o histórico. O modelo de voz pode precisar de internet no primeiro uso. O FFprobe é opcional e fica fora do pacote.

1. Em **Menu**, escolha **Ligar Modo Visão** para [revisar um vídeo](VISION.md) ou **Conferir o vídeo antes de entregar** para [procurar possíveis problemas](PREFLIGHT.md). Abra o projeto antes da revisão para manter o [histórico](HISTORY.md) no cartucho.
2. O [player integrado](PLAYER.md) precisa do Microsoft Edge WebView2 Runtime. Sem ele, o GRIN tenta o navegador padrão. Para [gravar a tela](CAPTURE.md), clique em **Abrir no navegador** antes de iniciar. Confira o download antes de fechar a aba.
3. **Mais ações → Painéis de edição** oferece o [painel do Premiere](PREMIERE.md) e a [janela do Resolve](RESOLVE.md). Instalar é opcional. O painel do Premiere não tem assinatura. O suporte do Resolve depende da edição. Confira o destino numa cópia da sequência antes de importar.
4. Em **Ajustes**, escolha o tamanho do texto, mantenha a janela em primeiro plano, reduza o movimento ou ative o modo mini durante a edição. No Windows, o modo mini identifica o processo em primeiro plano. Ele não identifica o projeto aberto no editor.

Use Tab e Enter para selecionar e abrir uma ação. Page Up e Page Down rolam a página. Esc volta. Para testar sem usar material pessoal, escolha **Ver o tour**.

## English

**Local Windows test build.** Keep `grin.exe` and `_internal` together. Launch the executable. A portable build with both optional components includes Python, the speech library and FFmpeg. GRIN stores its profile under `%LOCALAPPDATA%\GRIN`. Moving the app to another computer leaves history behind. The speech model may need internet access on first use. FFprobe remains optional and separate.

1. Choose **Start Vision Mode** to [review a video](VISION.md) or **Check a video before delivery** to [scan a render](PREFLIGHT.md). Open a project first to attach [review history](HISTORY.md) to its cartridge.
2. The [built-in player](PLAYER.md) requires the Microsoft Edge WebView2 Runtime. GRIN tries your default browser when the runtime is unavailable. Choose **Open in browser** before [screen recording](CAPTURE.md). Verify the download before closing the tab.
3. **More actions → Editor panels** offers the optional [Premiere panel](PREMIERE.md) and [Resolve window](RESOLVE.md). Premiere's panel is unsigned. Resolve support varies by edition. Verify the target on a copy of the sequence before importing.
4. **Settings** controls text size, always on top, reduced motion and automatic mini mode. On Windows, mini mode identifies the foreground process. Project selection remains manual.

Tab selects an action and Enter opens it. Page Up and Page Down scroll. Esc goes back. **Take a tour** works without your own media.

## Local packaging for maintainers

Use a fresh **CPython 3.12 x64 Windows** virtual environment from the repository root. For source use, the optional `webview2` extra installs pywebview. The following local build uses separate, hash-pinned lists. The hosted workflow installs the base list only and uses browser playback and FFmpeg on PATH.

```powershell
python -m pip install --only-binary=:all: --require-hashes -r packaging/requirements-build.txt
python -m pip install --only-binary=:all: --no-binary=proxy_tools --no-build-isolation --require-hashes -r packaging/requirements-webview.txt
python -m pip install --only-binary=:all: --require-hashes -r packaging/requirements-ffmpeg.txt
python -m pip check
$env:GRIN_BUNDLE_FFMPEG = '1'
python -m PyInstaller --distpath dist/ux030 packaging/grin.spec
Remove-Item Env:GRIN_BUNDLE_FFMPEG
```

The source-only exception applies to `proxy_tools`, built with the base environment's pinned tools. The optional FFmpeg fallback is used only by a frozen executable when PATH lookup fails. It checks the exact binary name and SHA-256 in the bundled runtime folder. Leave the environment variable unset to omit it.

**Keep this FFmpeg bundle local.** The pinned imageio-ffmpeg wheel contains a separate Gyan FFmpeg 9.0.2 executable built with GPL and version 3 enabled. Its own `-L` output identifies GPL v3 or later. Before distributing any such binary, check [FFmpeg licensing](https://ffmpeg.org/legal.html), the [GPL terms, especially section 6](https://gcc.gnu.org/onlinedocs/libstdc%2B%2B/manual/appendix_gpl.html) and all third-party notices. Prepare the applicable license text, notices, matching complete corresponding source including required build scripts, and a compliant way to provide it to recipients. The project's MIT license does not cover the bundled third-party executable. This local build does not package that source or establish release compliance.
