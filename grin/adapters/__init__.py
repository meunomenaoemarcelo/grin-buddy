"""Static registry. Only reviewed code shipped with GRIN can provide an adapter."""
from typing import NamedTuple

from grin import store
from grin.adapters import audacity, premiere, resolve

SCHEMA = 1


class Adapter(NamedTuple):
    name: str
    capability: str
    permissions: tuple[str, ...]
    manual: bool = False


# No external manifests, import paths or command strings.
EXPORT = ("review.read", "grin.output")
REGISTRY = {
    "resolve": Adapter("DaVinci Resolve", "markers.export", EXPORT, manual=True),
    "premiere": Adapter("Adobe Premiere Pro", "markers.export", EXPORT, manual=True),
    "audacity": Adapter("Audacity", "markers.export", EXPORT),
    "handbrake": Adapter("HandBrakeCLI", "conversion.progress", ("run.stdout", "progress.write")),
    "blender": Adapter("Blender", "render.events", ("render.read", "progress.write")),
}
NAMES = {key: spec.name for key, spec in REGISTRY.items() if not spec.manual}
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
