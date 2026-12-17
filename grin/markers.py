"""Turns review notes into timeline markers. Times are seconds from the start of the reviewed video."""
import csv
from fractions import Fraction
import io
import json
from math import floor
from pathlib import Path
import re
from xml.sax.saxutils import escape

from grin import store

NTSC = {23.976: Fraction(24000, 1001), 29.97: Fraction(30000, 1001), 47.952: Fraction(48000, 1001),
        59.94: Fraction(60000, 1001), 119.88: Fraction(120000, 1001)}


def rate(fps):
    """23.976, 29.97... become the exact fractions. Anything else stays as it is."""
    fps = float(fps)
    if not 1 <= fps <= 240:
        raise ValueError("fps must be between 1 and 240")
    for value, exact in NTSC.items():
        if abs(fps - value) < 0.01:
            return exact
    return Fraction(fps).limit_denominator(1000)


def frame(seconds, fps):
    """Nearest frame, halves up, the same as the Resolve script."""
    return max(0, floor(Fraction(seconds).limit_denominator(100000) * rate(fps) + Fraction(1, 2)))


def timecode(frames, fps):
    """Non-drop timecode."""
    base = round(rate(fps))
    s, f = divmod(frames, base)
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}:{f:02}"


def start_frames(text, fps):
    m = re.fullmatch(r"(\d{1,2}):([0-5]\d):([0-5]\d)[:;](\d{1,3})", text.strip())
    base = round(rate(fps))
    if not m or int(m[4]) >= base:
        raise ValueError("Start timecode looks like 01:00:00:00")
    h, mi, s, f = map(int, m.groups())
    return ((h * 60 + mi) * 60 + s) * base + f


def clean(text):
    return " ".join(str(text).split())


def edl(notes, fps, start="01:00:00:00"):
    """DaVinci Resolve: Timeline > Import > Timeline Markers from EDL."""
    zero = start_frames(start, fps)
    out = ["TITLE: GRIN", "FCM: NON-DROP FRAME", ""]
    for i, n in enumerate(notes, 1):
        at = zero + frame(n["t"], fps)
        a, b = timecode(at, fps), timecode(at + 1, fps)
        out += [f"{i:03}  001      V     C        {a} {b} {a} {b}",
                f" |C:ResolveColorYellow |M:{clean(n['text']).replace('|', '/')} |D:1", ""]
    return "\n".join(out)


def premiere_xml(notes, fps, video, duration, width=1920, height=1080):
    """Final Cut Pro 7 XML, which Premiere imports: a sequence with the video and one marker per note."""
    exact, total = rate(fps), max(1, frame(duration, fps))
    ntsc = "TRUE" if exact.denominator == 1001 else "FALSE"
    tempo = f"<rate><timebase>{round(exact)}</timebase><ntsc>{ntsc}</ntsc></rate>"
    video = Path(video)
    name, uri = escape(video.name), escape(video.absolute().as_uri())
    marks = "".join(
        f"<marker><name>{escape(clean(n['text'])[:60])}</name><comment>{escape(clean(n['text']))}</comment>"
        f"<in>{frame(n['t'], fps)}</in><out>-1</out></marker>" for n in notes)
    # Premiere 2022 otherwise defaults to a PAL aspect ratio even for HD footage.
    size = (f"<width>{int(width)}</width><height>{int(height)}</height>"
            "<pixelaspectratio>square</pixelaspectratio>")

    def clip(id, inside):
        return (f'<clipitem id="{id}"><name>{name}</name><duration>{total}</duration>{tempo}<start>0</start>'
                f"<end>{total}</end><in>0</in><out>{total}</out>{inside}</clipitem>")

    file = (f'<file id="file-1"><name>{name}</name><pathurl>{uri}</pathurl>{tempo}<duration>{total}</duration>'
            f"<media><video><samplecharacteristics>{size}</samplecharacteristics></video>"
            "<audio><channelcount>2</channelcount></audio></media></file>")
    sound = ('<file id="file-1"/><sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4"><sequence id="grin">'
            f"<name>GRIN review - {escape(video.stem)}</name><duration>{total}</duration>{tempo}"
            f"<media><video><format><samplecharacteristics>{tempo}{size}</samplecharacteristics></format>"
            f"<track>{clip('v1', file)}</track></video><audio><track>{clip('a1', sound)}</track></audio></media>"
            f"{marks}</sequence></xmeml>\n")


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
    rows.writerows([f"{n['t']:.3f}", n["timecode"], frame(n["t"], fps), cell(n["text"]), n["by"]] for n in notes)
    text = [f"# Review of {clean(review['video_name'])}", "",
            f"{len(notes)} notes. Times count from the start of the video ({fps:g} fps).", ""]
    for n in notes:
        picture = f" ([frame]({n['frame']}))" if n.get("frame") else ""
        text.append(f"- **{clock(n['t'])}** {clean(n['text'])}{picture}")
    files = {"notes.md": "\n".join(text) + "\n",
             "markers.csv": table.getvalue(),
             "markers-resolve.edl": edl(notes, fps, review["start"]),
             "markers-premiere.xml": premiere_xml(notes, fps, review["video"], review["duration"],
                                                  review.get("width") or 1920, review.get("height") or 1080),
             "review.json": json.dumps(review | dict(notes=notes), ensure_ascii=False, indent=1)}
    for name, content in files.items():
        store.write_text(folder / name, content)
    # Read by the "GRIN Import Markers" script inside Resolve.
    store.write_text(store.home() / "latest-markers.tsv",
                     "".join(f"{n['t']:.4f}\t{clean(n['text'])}\n" for n in notes))
    return list(files)
