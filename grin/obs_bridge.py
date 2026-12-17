"""Optional OBS Python script. No recording controls or output paths."""
from pathlib import Path
import sys

import obspython as obs

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from grin.adapters.obs import Recording
finally:
    sys.path.pop(0)

recording = Recording()


def on_event(event):
    if event == obs.OBS_FRONTEND_EVENT_RECORDING_STARTED:
        recording.start()
    elif event == obs.OBS_FRONTEND_EVENT_RECORDING_STOPPED:
        recording.stop()
    elif event == obs.OBS_FRONTEND_EVENT_RECORDING_PAUSED:
        recording.update(True)
    elif event == obs.OBS_FRONTEND_EVENT_RECORDING_UNPAUSED:
        recording.update(False)


def heartbeat():
    recording.update()


def script_load(settings):
    obs.obs_frontend_add_event_callback(on_event)
    obs.timer_add(heartbeat, 30000)


def script_unload():
    obs.timer_remove(heartbeat)
    obs.obs_frontend_remove_event_callback(on_event)
    recording.stop(unload=True)
