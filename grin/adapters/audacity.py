"""Point labels in seconds from the start of the reviewed media."""
import math
import re

from grin.i18n import t


def export(review):
    lines = []
    for note in review["notes"]:
        at = note["t"]
        if not math.isfinite(at) or at < 0:
            raise ValueError(t("label_time"))
        text = re.sub(r"[\t\r\n\x00]+", " ", note["text"])
        lines.append(f"{at:.6f}\t{at:.6f}\t{text}\n")
    return "labels-audacity.txt", "".join(lines)
