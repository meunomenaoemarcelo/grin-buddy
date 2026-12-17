# GRIN

```
  (o)_(o)
 (  \_/  )     the desktop frog that helps
 /|     |\     video editors and their AI agents
(_/'---'\_)
```

[Português](README.pt-BR.md) · [Website](https://meunomenaoemarcelo.github.io/grin-buddy/) · [Watch the video (1 min)](https://meunomenaoemarcelo.github.io/grin-buddy/media/grin-en.mp4)

GRIN is a small frog that sits in the corner of your screen. It does four things:

- **Watches your exports.** It shows progress and tells you when a video is done or failed.
- **Remembers your projects.** Drop a project folder on the frog and it becomes a *cartridge*. When you eject it, GRIN asks where you stopped. Next time, it tells you.
- **Turns your voice into markers.** Watch a cut, say "this shot is too long", and export timed notes as EDL, XML or CSV.
- **Gives your AI agent a place to talk to you.** Claude Code, Codex or any other agent can show what it is doing, ask before it goes on, and read your review notes.

It runs on your computer. There is no account, no telemetry and no API key.

![GRIN showing two jobs, a project, the review tab and a question from an agent](docs/media/window.png)

![Saying "this shot is too long" while watching a cut puts a marker on the timeline](docs/media/grin-markers.gif)

## Install

**Windows, without Python.** Download `GRIN-windows.zip` from the [latest release](https://github.com/meunomenaoemarcelo/grin-buddy/releases/latest), unzip it anywhere and open `grin.exe`. Voice notes are included. For agents and the command line, use the full path to `grin.exe` where this page says `grin`.

**With Python.** You need [Python 3.10 or newer](https://www.python.org/downloads/). In a terminal:

```
pip install "grin-buddy[voice] @ https://github.com/meunomenaoemarcelo/grin-buddy/archive/refs/tags/v0.1.2.zip"
grin
```

`[voice]` installs the speech recognizer, [faster-whisper](https://github.com/SYSTRAN/faster-whisper). Leave it out if you only want to type notes. The speech model downloads the first time you use it, then works offline.

If the terminal does not find `grin`, use `python -m grin`.

[ffmpeg](https://ffmpeg.org/download.html) is optional. With it, GRIN knows the frame rate of your video and saves a still for each note.

## What works today

This is version 0.1. I would rather tell you what is missing than let you find out.

| | Status |
|---|---|
| Windows 11 | Developed and tested here |
| macOS, Linux | Written to work there, but nobody has tried it yet. No hotkey, file drop or notifications |
| ffmpeg, Blender and scripts, through `grin run` | Progress in % |
| Resolve Free 21.1.1 renders | Folder monitoring detected an MP4 export in progress and its completion. GRIN Watch Renders could not write the percentage |
| Premiere Pro 2022 exports | Folder monitoring detected an AVI export in progress and its completion, without a percentage. Media Encoder remains untested |
| Resolve Free 21.1.1 markers | EDL import preserved both labels at frames 60 and 246 at 24 fps. GRIN Import Markers could not read the review |
| Premiere Pro 2022 markers | XML import created a sequence with both labels at frames 60 and 246 at 24 fps |

If you try something from this table that says "not yet", please [open an issue](https://github.com/meunomenaoemarcelo/grin-buddy/issues) and say how it went.

## Optional adapters on the `adaptativo` branch

Run `python -m grin` from this checkout. The published 0.1.2 release predates these features.

| Windows test | Result |
|---|---|
| Audacity 3.7.9 | Imported and re-exported two point labels at 1.250 s and 3.750 s with accented text |
| HandBrakeCLI 1.11.2 | Eight-second video, two passes, missing input and Ctrl+C cancellation |
| Blender 5.2.3 LTS | Background events for a still, animation (1, 3 and 5) and Ctrl+C. No events after disabling |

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
- It does not change your projects. Markers go into new files, or into Resolve when you run the script.
- It does not send anything anywhere. Only the speech model is downloaded, once. An agent you connect can read your notes and may send them to its own company.
- Nothing blinks or flashes.

GRIN keeps its files in `%LOCALAPPDATA%\GRIN` (Windows), `~/Library/Application Support/GRIN` (macOS) or `~/.local/share/grin` (Linux). Delete the folder and it forgets everything.

## Help

Good first contributions are in the [issues](https://github.com/meunomenaoemarcelo/grin-buddy/issues). [CONTRIBUTING.md](CONTRIBUTING.md) explains how to run the tests.

Made by [meunomenaoemarcelo](https://github.com/meunomenaoemarcelo) with Claude and Codex. [MIT license](LICENSE). Not affiliated with Adobe, Blackmagic Design, Anthropic or OpenAI.
