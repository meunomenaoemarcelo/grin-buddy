"""OBS frontend events describe recording state, not file integrity."""
import uuid

from grin import adapters, progress
from grin.i18n import t


class Recording:
    job = None
    paused = False

    def start(self):
        if not self.job and "obs" in adapters.choices():
            self.job = "obs-" + uuid.uuid4().hex
            self.update(False)

    def update(self, paused=None):
        if not self.job:
            return
        if "obs" not in adapters.choices():
            self.job = None
            return
        if paused is not None:
            self.paused = paused
        progress.mark(self.job, t("obs_name"), step=t("paused") if self.paused else "", source="obs")

    def stop(self, unload=False):
        job, self.job = self.job, None
        if job and "obs" in adapters.choices():
            progress.mark(job, t("obs_name"), step=t("obs_unload" if unload else "obs_stop"),
                          state="error" if unload else "ok", source="obs")
