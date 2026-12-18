"""Best-effort previews. The original audio and the final timed transcript stay independent."""
from io import BytesIO
import logging
import threading

from grin import review


class _Preview:
    def __init__(self):
        self.lock = threading.Lock()
        self.model = None


def preview(session, data):
    """Run on the HTTP request thread. Never make the UI or final recording wait for inference."""
    with session.lock:
        if session.state != "recording" or not 0 < len(data) <= 1024 * 1024:
            raise ValueError("Invalid preview")
        if not review.has_whisper():
            return {"unavailable": True}
        if session.preview is None:
            session.preview = _Preview()
        work = session.preview
    if not work.lock.acquire(blocking=False):
        return {"busy": True}
    try:
        if work.model is None:
            work.model = review.load_model()
        segments = review.transcribe(BytesIO(data), model=work.model)
        text = " ".join(sentence for _, sentence in segments)[:1000]
        with session.lock:
            return {"text": text if session.preview is work else ""}
    except Exception:
        logging.exception("GRIN live preview")
        return {"unavailable": True}
    finally:
        work.lock.release()


def finish(session):
    """Invalidate any preview still in progress, even when a new session starts immediately."""
    with session.lock:
        session.preview = None
