"""Questions from agents to the person. GRIN only records the answer. It never acts on it."""
import time
from uuid import uuid4

from grin import store


def ask(question, options=("yes", "no"), detail="", source="agent"):
    question, detail = str(question).strip()[:300], str(detail).strip()[:600]
    options = [str(o).strip()[:24] for o in options]
    if not question or not 1 <= len(options) <= 4 or not all(options) or len(set(options)) != len(options):
        raise ValueError("A question needs a text and 1 to 4 different options")
    id = uuid4().hex[:12]
    store.write(store.folder("asks") / f"{id}.json",
                dict(id=id, question=question, detail=detail, options=options, source=str(source)[:40],
                     created=time.time(), answer=None))
    return id


def _load(path):
    d = store.read(path)
    ok = (isinstance(d.get("question"), str) and isinstance(d.get("options"), list) and 1 <= len(d["options"]) <= 4
          and all(isinstance(o, str) for o in d["options"]) and isinstance(d.get("created"), (int, float)))
    return dict(d, id=path.stem) if ok else None


def pending():
    found = [d for p in store.folder("asks").glob("*.json") if (d := _load(p)) and d.get("answer") is None
             and time.time() - d["created"] < 7 * 86400]
    return sorted(found, key=lambda d: d["created"])


def get(id):
    if not str(id).isalnum():
        raise ValueError("Unknown question")
    d = _load(store.folder("asks") / f"{id}.json")
    if not d:
        raise ValueError("Unknown question")
    return d


def answer(id, option):
    path = store.folder("asks") / f"{get(id)['id']}.json"
    with store.locked(path):
        d = get(id)
        if option not in d["options"]:
            raise ValueError("That is not one of the options")
        store.write(path, d | dict(answer=option, answered=time.time()))


def wait(id, seconds):
    """Answer or None. Between checks it only looks at the file's timestamp, which costs almost nothing."""
    end = time.monotonic() + seconds
    path = store.folder("asks") / f"{get(id)['id']}.json"
    seen = _stamp(path)       # stamp first, then read: an answer written in between is seen next time
    d = get(id)
    while d.get("answer") is None and time.monotonic() < end:
        time.sleep(0.25)
        stamp = _stamp(path)
        if stamp != seen:
            seen, d = stamp, get(id)
    return d.get("answer") if d.get("answer") is not None else get(id).get("answer")


def _stamp(path):
    try:
        info = path.stat()
        return info.st_mtime_ns, info.st_size
    except OSError:
        return None
