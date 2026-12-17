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
pip install "grin-buddy[voice] @ https://github.com/meunomenaoemarcelo/grin-buddy/archive/refs/tags/v0.1.1.zip"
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
| DaVinci Resolve render progress | GRIN Watch Renders reported 40% and completion with a simulated queue in Resolve 21.1.1’s Lua interpreter. A real render is still untested |
| Premiere, Media Encoder and any other editor | "Exporting" and "done", by watching your export folder. No %, because they do not publish it |
| Markers in Resolve | EDL export tested at 24 fps. GRIN Import Markers skipped duplicates on a simulated timeline. Both import methods still need testing inside Resolve |
| Markers in Premiere | By XML, which opens as a new sequence. Not yet tried inside Premiere |

If you try something from this table that says "not yet", please [open an issue](https://github.com/meunomenaoemarcelo/grin-buddy/issues) and say how it went.

## Use it

**The frog.** Press `Win+Shift+G` to call it. Type `/` to see every command. Drag it anywhere. Change the hotkey with `grin set hotkey ctrl+alt+g` and restart it.

**Exports.** On the first run, GRIN asks where your exports land. For a percentage, run the command through it:

```
grin run -- ffmpeg -i cut.mov -c:v libx264 cut.mp4
grin run --name "Title render" -- blender -b title.blend -s 1 -e 240 -a
```

**DaVinci Resolve.** Type `/resolve` once and restart Resolve. Then choose *Workspace > Scripts > GRIN Watch Renders*. It only reads the render queue.

**Review.** Type `/review` and choose an mp4. Speak while you watch. You can pause, go back and change the speed: each note keeps the right time. Check the text, then save. You get:

| File | For |
|---|---|
| `markers-premiere.xml` | Premiere: *File > Import* |
| `markers-resolve.edl` | Resolve: *Timeline > Import > Timeline Markers from EDL*. Alternatively, *GRIN Import Markers* reads the latest saved review directly |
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
