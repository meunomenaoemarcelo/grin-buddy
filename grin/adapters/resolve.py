from grin.timing import clean, frame, rate, start_frames, timecode


def edl(notes, fps, start="01:00:00:00"):
    """DaVinci Resolve: Timeline > Import > Timeline Markers from EDL."""
    zero = start_frames(start, fps)
    day = 86400 * round(rate(fps))
    out = ["TITLE: GRIN", "FCM: NON-DROP FRAME", ""]
    for i, n in enumerate(notes, 1):
        at = zero + frame(n["t"], fps)
        a, b = timecode(at % day, fps), timecode((at + 1) % day, fps)
        out += [f"{i:03}  001      V     C        {a} {b} {a} {b}",
                f" |C:ResolveColorYellow |M:{clean(n['text']).replace('|', '/')} |D:1", ""]
    return "\n".join(out)


def export(review):
    return "markers-resolve.edl", edl(review["notes"], review["fps"], review["start"])
