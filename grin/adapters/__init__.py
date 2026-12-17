"""Static registry. Only reviewed code shipped with GRIN can provide an adapter."""
from pathlib import Path
import tempfile
from typing import NamedTuple

from grin import i18n, store
from grin.adapters import audacity, premiere, resolve, sheets

SCHEMA = 1


class Adapter(NamedTuple):
    name: str
    capability: str
    permissions: tuple[str, ...]
    manual: bool = False
    media: str = "video"
    layout: str = "seconds"


# No external manifests, import paths or command strings.
EXPORT = ("review.read", "grin.output")
REGISTRY = {
    "resolve": Adapter("DaVinci Resolve", "markers.export", EXPORT, manual=True),
    "premiere": Adapter("Adobe Premiere Pro", "markers.export", EXPORT, manual=True),
    "audacity": Adapter("Audacity", "markers.export", EXPORT, media="audio"),
    "obs": Adapter("OBS Studio", "recording.events", ("recording.read", "progress.write")),
    "aftereffects": Adapter("Adobe After Effects", "notes.export", EXPORT, True, "motion", "frames"),
    "encoder": Adapter("Adobe Media Encoder", "notes.export", EXPORT, True, "encode"),
    "finalcut": Adapter("Final Cut Pro", "notes.export", EXPORT, True, "video", "frames"),
    "avid": Adapter("Avid Media Composer", "notes.export", EXPORT, True, "video", "tc"),
    "capcut": Adapter("CapCut", "notes.export", EXPORT, True),
    "photoshop": Adapter("Adobe Photoshop", "notes.export", EXPORT, True, "image", "layer"),
    "lightroom": Adapter("Adobe Lightroom Classic", "notes.export", EXPORT, True, "photo", "rating"),
    "illustrator": Adapter("Adobe Illustrator", "notes.export", EXPORT, True, "design", "artboard"),
    "audition": Adapter("Adobe Audition", "notes.export", EXPORT, True, "audio"),
    "protools": Adapter("Pro Tools", "notes.export", EXPORT, True, "audio", "tc"),
    "logic": Adapter("Logic Pro", "notes.export", EXPORT, True, "audio"),
    "ableton": Adapter("Ableton Live", "notes.export", EXPORT, True, "audio"),
    "reaper": Adapter("REAPER", "notes.export", EXPORT, True, "audio"),
    "cinema4d": Adapter("Cinema 4D", "notes.export", EXPORT, True, "motion", "frames"),
    "handbrake": Adapter("HandBrake", "conversion.progress", ("run.stdout", "progress.write")),
    "blender": Adapter("Blender", "render.events", ("render.read", "progress.write"), media="motion", layout="frames"),
}
NAMES = {key: spec.name for key, spec in REGISTRY.items() if not spec.manual}
NAMES["handbrake"] = "HandBrakeCLI"
EXPORTERS = {"resolve": resolve, "premiere": premiere, "audacity": audacity}


def choices():
    data = store.read(store.home() / "adapters.json")
    if type(data.get("schema")) is not int or data["schema"] != SCHEMA:
        return set()
    return {key for key in NAMES if data.get(key) is True}


def save(selected):
    store.write(store.home() / "adapters.json",
                {"schema": SCHEMA, **{key: True for key in NAMES if key in selected}})


def exports(review):
    enabled = choices()
    for key, module in EXPORTERS.items():
        if REGISTRY[key].manual or key in enabled:
            yield module.export(review)


def export_latest(key):
    """One explicit request, one new folder, independent of resident integrations."""
    from grin import review
    if key not in REGISTRY:
        raise ValueError(key)
    data = review.latest()
    if not data:
        raise ValueError(i18n.t("no_saved_review"))
    try:
        data["notes"].sort(key=lambda n: n["t"])
        if key in EXPORTERS:
            name, body = EXPORTERS[key].export(data)
        else:
            name, body = sheets.export(key, REGISTRY[key], data)
    except (KeyError, TypeError, AttributeError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError(i18n.t("invalid_review")) from exc
    folder = tempfile.mkdtemp(prefix=key + "-", dir=store.folder("exports"))
    path = Path(folder) / name
    store.write_text(path, body)
    return path
