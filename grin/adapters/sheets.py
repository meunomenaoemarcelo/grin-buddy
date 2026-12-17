"""Human-readable sheets. Never infer a host timeline or document identifier."""
from grin.i18n import t
from grin.timing import clean, frame, rate, start_frames, timecode


def export(key, spec, review):
    layout, fps = spec.layout, review["fps"]
    lines = [spec.name + " · " + clean(review["video_name"])]
    if layout in ("rating", "layer", "artboard"):
        lines.append(t("sheet_" + layout))
    elif layout == "tc":
        zero = start_frames(review["start"], fps)
        lines.append(t("sheet_tc", rate(fps), review["start"]))
    elif layout == "frames":
        lines.append(t("sheet_frames", rate(fps)))
    else:
        lines.append(t("sheet_seconds"))
    for note in review["notes"]:
        at = note["t"]
        if layout == "tc":
            position = timecode(zero + frame(at, fps), fps)
        elif layout == "frames":
            position = str(frame(at, fps))
        elif layout in ("rating", "layer", "artboard"):
            lines.append("[ ] __________  __________  " + clean(note["text"]))
            continue
        else:
            position = ""
        lines.append(f"{at:.3f} s  {position}  {clean(note['text'])}")
    return f"notes-{key}.txt", "\n".join(lines) + "\n"
