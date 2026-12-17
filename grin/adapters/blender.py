"""Render lifecycle callbacks for blender_bridge.py."""
import uuid

from grin import adapters, progress
from grin.i18n import t

job = None


def start(scene):
    global job
    job = None
    if "blender" in adapters.choices():
        job = "blender-" + uuid.uuid4().hex
        progress.mark(job, t("blender_name"), source="blender")


def finish(scene, cancelled=False):
    global job
    current, job = job, None
    if current and "blender" in adapters.choices():
        progress.mark(current, t("blender_name"), None if cancelled else 100,
                      t("cancelled") if cancelled else "", "error" if cancelled else "ok",
                      source="blender")


def cancel(scene):
    finish(scene, True)


def register():
    from bpy.app import handlers
    if "blender" not in adapters.choices():
        return
    for callbacks, callback in ((handlers.render_init, start), (handlers.render_complete, finish),
                                (handlers.render_cancel, cancel)):
        if callback not in callbacks:
            callbacks.append(handlers.persistent(callback))
