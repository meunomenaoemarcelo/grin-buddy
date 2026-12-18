# GRIN Vision player

Choose a cut in GRIN. The Windows player and browser use the same review on this computer. For a browser-only feature, select **Open in browser** in GRIN before starting. Use one window for the session.

- **Type and draw** starts with no microphone. **Start with microphone** requests audio. Choose Live for preliminary phrases or After for only the full transcription. The audio is transcribed locally. Downloading the speech model may require an internet connection on first use.
- Click **Point** once on a frame, drag a **Region** or use **Draw** for one continuous stroke. Enter adds your note. A blank note with a drawing gets a label. Clear resets the current mark.
- Press **I** to set the start and **O** to set the end. Add the note to keep this range. The marker uses its start. Select a time to revisit the annotation, or replay a range. For a single marker replay runs for about three seconds.
- Space toggles playback. The arrows jump five seconds. N focuses the note field. F toggles full screen. Shift+S finishes recording and opens the editable notes. Select **Save markers** to commit changes.
- Video level affects playback only. Mic level affects the recorded review audio and Live preview. [Screen recording](CAPTURE.md) is separate and optional.
- GRIN remembers the playback position within a cartridge, keyed by file path, size and modification time. A replacement export usually starts fresh. **Resume** seeks to the saved position. Finish the session and save notes before closing. Resume does not restore an unfinished recording.

## Notes for agents

The local review.json file and the default grin_notes response include optional `end` and `drawing`. All times are video seconds. A drawing stores `kind` (point, region or pen), `at` (the marked frame) and `points` (pairs of normalized x and y, origin at top left, no letterboxing). Region points describe opposite corners. Pen strokes are sampled up to 512 points. A still image, when available, is taken at the marked frame without burning the overlay into it. The edit timeline formats carry ordinary text markers. Geometry and ranges remain in JSON. Connected agents may transmit notes to their own services.

## Verification

The optional Chrome smoke test uses locally generated synthetic media with substituted camera and screen APIs. It requires Playwright for Python, Chrome and FFmpeg on PATH. Set GRIN_BROWSER_TEST=1 and run `python -m unittest discover tests -p test_vision_web.py`. GRIN_CHANNEL can select another installed Playwright browser channel. The standard unit suite does not launch a browser.
