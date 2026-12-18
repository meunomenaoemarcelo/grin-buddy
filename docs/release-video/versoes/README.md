# GRIN version clips

Each JSON file describes a vertical animation in English and Portuguese. The development clip is labeled as a preview. These are illustrations of the workflow, not screen recordings. The renderer reuses the GRIN canvas and sound effects. It does not use personal project files.

On Windows with Cascadia Mono, Google Chrome, FFmpeg and FFprobe available, install the tooling in a development environment with `python -m pip install playwright numpy scipy`. Run from the repository root.

```powershell
python docs/release-video/versoes/render.py v0.3.0.dev1
python docs/release-video/versoes/validar.py v0.3.0.dev1
```

Replace the version with `--todas` for the six clips in this folder, each with two languages. The original v0.2.0 has its own renderer one directory up. The version renderer replaces the corresponding MP4 and JPG files in `docs/media`. Each scene uses a transition of 0.8 seconds. The validator creates local contact sheets and a JSON report in `conferencia/`. Inspect the frames and audio before publishing.
