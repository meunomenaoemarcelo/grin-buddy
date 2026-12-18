# GRIN

```
  (o)_(o)
 (  \_/  )     the desktop frog that helps
 /|     |\     video editors and their AI agents
(_/'---'\_)
```

[Português](README.pt-BR.md) · [Website](https://meunomenaoemarcelo.github.io/grin-buddy/) · [Watch the video (1 min)](https://meunomenaoemarcelo.github.io/grin-buddy/media/grin-en.mp4)

GRIN is a small frog that sits in the corner of your screen. It does four things:

- **Watches your exports.** It reports stable files and shows progress from commands.
- **Remembers your projects.** Drop a project folder on the frog and it becomes a *cartridge*. When you eject it, GRIN asks where you stopped. Next time, it tells you.
- **Turns your voice into markers.** Watch a cut, say "this shot is too long", and export timed notes as EDL, XML or CSV.
- **Gives your AI agent a place to talk to you.** Claude Code, Codex or any other agent can show what it is doing, ask before it goes on, and read your review notes.

It runs on your computer. There is no account, no telemetry and no API key.

![GRIN showing two jobs, a project, the review tab and a question from an agent](docs/media/window.png)

![Saying "this shot is too long" while watching a cut puts a marker on the timeline](docs/media/grin-markers.gif)

## Install

**Windows, without Python.** Download `GRIN-windows.zip` from the [latest release](https://github.com/meunomenaoemarcelo/grin-buddy/releases/latest), unzip it anywhere and open `grin.exe`. Voice notes are included. For agents and the command line, use the full path to `grin.exe` where this page says `grin`.

If the release includes `SHA256SUMS`, download it alongside the ZIP. Before extracting, run these commands in PowerShell with GitHub CLI installed. Compare the hash with the entry in `SHA256SUMS` and check the build provenance. If the hashes differ or verification fails, leave the ZIP unopened.

```powershell
Get-FileHash .\GRIN-windows.zip -Algorithm SHA256
gh attestation verify GRIN-windows.zip --repo meunomenaoemarcelo/grin-buddy --source-ref refs/tags/v0.2.2
```

**With Python.** You need [Python 3.10 or newer](https://www.python.org/downloads/). In a terminal:

```
pip install "grin-buddy[voice] @ https://github.com/meunomenaoemarcelo/grin-buddy/archive/refs/tags/v0.2.2.zip"
grin
```

`[voice]` installs the speech recognizer, [faster-whisper](https://github.com/SYSTRAN/faster-whisper). Leave it out if you only want to type notes. The speech model downloads the first time you use it, then works offline.

If the terminal does not find `grin`, use `python -m grin`.

[ffmpeg](https://ffmpeg.org/download.html) is optional. With it, GRIN knows the frame rate of your video and saves a still for each note.

## What works today

This describes version 0.2.2, the latest release. I would rather tell you what is missing than let you find out.

| | Status |
|---|---|
| Windows 11 | Developed and tested here |
| macOS, Linux | Written to work there, but nobody has tried it yet. No hotkey, file drop or notifications |
| ffmpeg, Blender and scripts, through `grin run` | Progress in % |
| Resolve Free 21.1.1 renders | Folder monitoring detected an MP4 export in progress and its completion. GRIN Watch Renders could not write the percentage |
| Premiere Pro 2022 exports | Folder monitoring detected an AVI export in progress and its completion, without a percentage. The Media Encoder queue remains untested |
| Resolve Free 21.1.1 markers | EDL import preserved both labels at frames 60 and 246 at 24 fps. GRIN Import Markers could not read the review |
| Premiere Pro 2022 markers | XML import created a sequence with both labels at frames 60 and 246 at 24 fps |

If you try something from this table that says "not yet", please [open an issue](https://github.com/meunomenaoemarcelo/grin-buddy/issues) and say how it went.

## Optional adapters

These adapters ship in releases since 0.2.0, including 0.2.2.

Open `/apps` → **Export folders and notes** and select an app. **Choose folder** saves one local folder per app in `watches.json`. The frog watches it whenever it runs. **Stop watching** revokes that choice. **Export last review** writes notes to a fresh subfolder under GRIN’s `exports`. Premiere XML includes the local video path. Exporting notes leaves folder settings unchanged.

Every profile offers on-demand detection, an output filter and readable notes from a video review. Fill in documents, layers, artboards, photo IDs and ratings by hand. Check the session offset before using non-drop timecode. Seconds are independent of musical bars.

**Tested in app** refers to earlier Windows tests of the listed feature. **Tested with a sample file** covers GRIN alone. Final Cut Pro and Logic Pro require a Mac. Restricted APIs limit Avid, CapCut and Pro Tools to folders and external notes.

| Application | Validation | Scope |
|---|---|---|
| Premiere Pro | tested in app | XML and AVI, Premiere 2022 |
| After Effects | tested with a sample file | EXR, frames and simulated aerender log |
| Media Encoder | tested with a sample file | MP4 and notes in seconds |
| DaVinci Resolve | tested in app | EDL and MP4, Free 21.1.1 |
| Final Cut Pro | tested with a sample file | MP4 and zero-based frames |
| Avid Media Composer | tested with a sample file | MP4 and review start timecode |
| CapCut | tested with a sample file | Local detection, MP4 and seconds |
| Photoshop | tested with a sample file | PNG and layer checklist |
| Lightroom Classic | tested with a sample file | Local detection, JPEG, ID and rating fields |
| Illustrator | tested with a sample file | SVG and artboard checklist |
| Audition | tested with a sample file | WAV and seconds |
| Pro Tools | tested with a sample file | WAV and review start timecode |
| Logic Pro | tested with a sample file | WAV and seconds |
| Ableton Live | tested with a sample file | WAV and seconds |
| REAPER | tested with a sample file | WAV and seconds |
| Audacity | tested in app | TXT imported and re-exported in 3.7.9 |
| Blender | tested in app | Still, animation and cancellation in 5.2.3 LTS |
| Cinema 4D | tested with a sample file | EXR and zero-based frames |
| OBS Studio | tested with a sample file | MP4 and simulated recording events |
| HandBrake | tested in app | CLI 1.11.2, two passes, failure and cancellation |

```powershell
python -m grin apps --catalog
python -m grin apps --watch reaper "D:\Exports"
python -m grin apps --notes reaper
python -m grin apps --unwatch reaper
```

Choose local folders only, avoiding network mounts. Existing files are ignored until they change. After 20 seconds without changes and a readability check, **File stable** describes a single file. Pauses can trigger false alerts. A folder cannot identify the writer or confirm success or the end of an image sequence. Avoid monitoring the same output via a bridge and folder together. General `/watch` folders remain independent.

- **After Effects** — For `aerender` launched via `grin run --`, an experimental reader uses explicit duration and frame counters. The exit code determines the process result.
- **OBS Studio** — Enable the extra feature, run `python -m grin apps --obs` and manually add that file under *Tools > Scripts* with Python configured. It reports recording start, pause, resume and stop locally. A stop event cannot confirm recording integrity. Remove the script in that window and disable the feature in GRIN to uninstall.
- **Resolve** — Use `/resolve` only to install the two optional scripts. To remove them, close Resolve and remove `GRIN Import Markers.lua` and `GRIN Watch Renders.lua` from the user’s `Fusion/Scripts/Utility` folder. See the warning about `latest-markers.tsv` below.

Open `/apps` on the frog. Find apps or choose manually, check the features you want and click **Enable selected**. Use **Disable** there to stop reporting. Jobs already running continue in the host. Discovery checks local app names, standard folders and PATH. `python -m grin apps` lists hints without saving an inventory or starting programs.

- **Audacity** — Save a new review. Open `labels-audacity.txt` via *File > Import > Labels* with audio aligned to the start of the video. No mod-script-pipe required.
- **HandBrakeCLI** — Install the CLI separately and supply its full path if outside PATH. Check the input, settings and new destination before running. GRIN requests JSON and weights each pass equally to estimate progress. The GUI queue is outside its scope.
- **Blender** — The optional `grin/blender_bridge.py` script reads render events and writes local progress without scene names. Load it with `-P` for one session. Restart without `-P` to remove it. Choose a new output and avoid combining the bridge with `grin run` for the same render.

PowerShell examples assume executables on PATH and your own input files.

```powershell
python -m grin run -- HandBrakeCLI -i input.mp4 -o new.mp4 -e x264 -b 700 --multi-pass
$bridge = python -m grin apps --blender
blender -b scene.blend -P "$bridge" -o "//new-render/frame_####" -f 1
```

## Use it

**The frog.** Press `Win+Shift+G` to call it. Type `/` to see every command. Drag it anywhere. Change the hotkey with `grin set hotkey ctrl+alt+g` and restart it.

**Exports.** On the first run, GRIN asks where your exports land. For a percentage, run the command through it:

```
grin run -- ffmpeg -i cut.mov -c:v libx264 cut.mp4
grin run --name "Title render" -- blender -b title.blend -s 1 -e 240 -a
```

**DaVinci Resolve.** Use `/watch` before exporting. In Resolve Free 21.1.1 the scripts installed by `/resolve` lack Lua file access. Use the EDL for markers.

**Warning about `latest-markers.tsv`.** Every saved review overwrites one global file, `latest-markers.tsv`, in GRIN's folder. It does not belong to a project. The legacy `GRIN Import Markers.lua` script reads it, so it imports the review saved last, which may come from another project. The file also keeps the note text in plain text. Check which review you saved last before you run the script.

**Review.** Type `/review` and choose an mp4. Speak while you watch. You can pause, go back and change the speed: each note keeps the right time. Check the text, then save. You get:

| File | For |
|---|---|
| `markers-premiere.xml` | Includes the local video path. Check before sharing. Premiere: *File > Import* |
| `markers-resolve.edl` | In the Media Pool, right-click the timeline and choose *Timelines > Import > Timeline Markers from EDL* |
| `markers.csv` | Spreadsheets and other editors |
| `notes.md`, `review.json`, `frames/` | You and your AI agent |

The times count from the first frame of the video, so export the whole timeline.

## For AI agents

GRIN is an [MCP](https://modelcontextprotocol.io) server:

```
claude mcp add grin -- grin mcp
codex mcp add grin -- grin mcp
```

| Tool | What it does |
|---|---|
| `grin_state` | Jobs running, project, where the editor stopped, decisions |
| `grin_notes` | The last review, with times and stills |
| `grin_progress` | Shows a task on the screen |
| `grin_ask`, `grin_answer` | Asks the editor a question with buttons |

Try: *"Read my GRIN notes and make a list of cuts."* Agents without MCP can use the command line. See [AGENTS.md](AGENTS.md).

## What GRIN will not do

- It does not delete, move or rename your files.
- GRIN exports marker files separately. Running an import script in your editor can add markers to the open project.
- It does not send anything anywhere. Only the speech model is downloaded, once. An agent you connect can read your notes and may send them to its own company.
- Nothing blinks or flashes.

GRIN keeps its files in `%LOCALAPPDATA%\GRIN` (Windows), `~/Library/Application Support/GRIN` (macOS) or `~/.local/share/grin` (Linux). Delete the folder and it forgets everything.

## In development (0.3.0.dev1, not released)

The published 0.2.2 downloads above do not include these experiments. Run `python -m grin` from the development source folder, or see [desktop controls and portable builds](docs/UX.md) for local Windows packaging.

Select **Start Vision Mode** and choose a local video. [Vision](docs/VISION.md) supports typed notes, live speech previews and transcription after playback. The [Windows player](docs/PLAYER.md) uses WebView2 when available. Choose **Open in browser** before [recording the screen](docs/CAPTURE.md). The first voice transcription may download a model.

- [Review history](docs/HISTORY.md). Use `/history` to resolve or reopen notes across cuts of the same project.
- [Preflight](docs/PREFLIGHT.md). Run `grin preflight VIDEO` with local FFmpeg to flag possible black frames, silence and frozen video for review.
- [Tour](docs/ONBOARDING.md). Try a simulated review without your own media.

**More actions → Editor panels** offers an [unsigned Premiere Pro 2022 CEP panel](docs/PREMIERE.md) and a [Resolve Lua window](docs/RESOLVE.md). Premiere may require a CEP development setup. Resolve support varies by edition. Both need real editor testing. The standalone scripts remain available via `/export`. Work on a copy of the sequence. A confirmed import can leave partial markers if interrupted.

The legacy `latest-markers.tsv` stays global. Read the warning in [Use it](#use-it).

## Help

Good first contributions are in the [issues](https://github.com/meunomenaoemarcelo/grin-buddy/issues). [CONTRIBUTING.md](CONTRIBUTING.md) explains how to run the tests.

Made by [meunomenaoemarcelo](https://github.com/meunomenaoemarcelo) with Claude and Codex. [MIT license](LICENSE). Not affiliated with Adobe, Blackmagic Design, Anthropic or OpenAI.
