"""Turns review notes into timeline markers. Times are seconds from the start of the reviewed video."""
import csv
import io
import json
from pathlib import Path

from grin import adapters, store
from grin.adapters.premiere import premiere_xml
from grin.adapters.resolve import edl
from grin.timing import clean, frame, rate, start_frames, timecode

# Kept importable from here for scripts written against GRIN 0.1.
__all__ = ["clock", "cell", "export", "clean", "frame", "timecode", "premiere_xml", "edl", "rate", "start_frames"]


def clock(t):
    t = max(0, t)
    return f"{int(t) // 60:02}:{int(t) % 60:02}.{int(t * 10) % 10}"


def cell(text):
    """A leading = + - @ would run as a formula when the file opens in a spreadsheet."""
    text = clean(text)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def export(folder, review):
    """Write every format next to review.json. Returns the file names."""
    folder, fps = Path(folder), review["fps"]
    notes = sorted(review["notes"], key=lambda n: n["t"])
    for n in notes:
        n["timecode"] = timecode(frame(n["t"], fps), fps)
    table = io.StringIO()
    rows = csv.writer(table, lineterminator="\n")
    rows.writerow(["seconds", "timecode", "frame", "note", "from"])
    rows.writerows([f"{n['t']:.3f}", n["timecode"], frame(n["t"], fps), cell(n["text"]), cell(n["by"])] for n in notes)
    text = [f"# Review of {clean(review['video_name'])}", "",
            f"{len(notes)} notes. Times count from the start of the video ({fps:g} fps).", ""]
    for n in notes:
        picture = f" ([frame]({n['frame']}))" if n.get("frame") else ""
        text.append(f"- **{clock(n['t'])}** {clean(n['text'])}{picture}")
    files = {"notes.md": "\n".join(text) + "\n",
             "markers.csv": table.getvalue(),
             **dict(adapters.exports(review | dict(notes=notes))),
             "review.json": json.dumps(review | dict(notes=notes), ensure_ascii=False, indent=1)}
    for name, content in files.items():
        store.write_text(folder / name, content)
    # Read by the "GRIN Import Markers" script inside Resolve.
    store.write_text(store.home() / "latest-markers.tsv",
                     "".join(f"{n['t']:.4f}\t{clean(n['text'])}\n" for n in notes))
    return list(files)
