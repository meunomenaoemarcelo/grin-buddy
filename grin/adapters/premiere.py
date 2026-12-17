from pathlib import Path
from xml.sax.saxutils import escape

from grin.timing import clean, frame, rate


def premiere_xml(notes, fps, video, duration, width=1920, height=1080):
    """Final Cut Pro 7 XML, which Premiere imports: a sequence with the video and one marker per note."""
    exact, total = rate(fps), max(1, frame(duration, fps))
    ntsc = "TRUE" if exact.denominator == 1001 else "FALSE"
    tempo = f"<rate><timebase>{round(exact)}</timebase><ntsc>{ntsc}</ntsc></rate>"
    video = Path(video)
    name, uri = escape(clean(video.name)), escape(video.absolute().as_uri())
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
            f"<name>GRIN review - {escape(clean(video.stem))}</name><duration>{total}</duration>{tempo}"
            f"<media><video><format><samplecharacteristics>{tempo}{size}</samplecharacteristics></format>"
            f"<track>{clip('v1', file)}</track></video><audio><track>{clip('a1', sound)}</track></audio></media>"
            f"{marks}</sequence></xmeml>\n")


def export(review):
    return "markers-premiere.xml", premiere_xml(
        review["notes"], review["fps"], review["video"], review["duration"],
        review.get("width") or 1920, review.get("height") or 1080)
