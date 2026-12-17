from fractions import Fraction
from math import floor
import re

from grin.i18n import t
from grin.safety import plain

NTSC = {23.976: Fraction(24000, 1001), 29.97: Fraction(30000, 1001), 47.952: Fraction(48000, 1001),
        59.94: Fraction(60000, 1001), 119.88: Fraction(120000, 1001)}


def rate(fps):
    """23.976, 29.97... become the exact fractions. Other rates use the integer export timebase."""
    fps = float(fps)
    if not 1 <= fps <= 240:
        raise ValueError(t("fps_range"))
    for value, exact in NTSC.items():
        if abs(fps - value) < 0.01:
            return exact
    return Fraction(round(fps))


def frame(seconds, fps):
    """Nearest frame, halves up, the same as the Resolve script."""
    return max(0, floor(Fraction(seconds).limit_denominator(100000) * rate(fps) + Fraction(1, 2)))


def timecode(frames, fps):
    """Non-drop timecode."""
    base = round(rate(fps))
    s, f = divmod(frames % (86400 * base), base)
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}:{f:02}"


def start_frames(text, fps):
    m = re.fullmatch(r"(\d{1,2}):([0-5]\d):([0-5]\d):(\d{1,3})", text.strip())
    base = round(rate(fps))
    if not m or int(m[1]) >= 24 or int(m[4]) >= base:
        raise ValueError(t("start_nondrop"))
    h, mi, s, f = map(int, m.groups())
    return ((h * 60 + mi) * 60 + s) * base + f


def clean(text):
    return plain(text).replace("\ufffe", "").replace("\uffff", "")
