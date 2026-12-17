"""Questions from agents to the person. GRIN only records the answer. It never acts on it."""
import time
from uuid import uuid4

from grin import store
from grin.safety import plain


def ask(question, options=("yes", "no"), detail="", source="agent"):
    question, detail = plain(question, 300), plain(detail, 600)
    options = [plain(o, 24) for o in options]
    if not question or not 1 <= len(options) <= 4 or not all(options) or len(set(options)) != len(options):
        raise ValueError("A question needs a text and 1 to 4 different options")
    id = uuid4().hex[:12]
    store.write(store.folder("asks") / f"{id}.json",
                dict(id=id, question=question, detail=detail, options=options, source=plain(source, 40),
                     created=time.time(), answer=None))
    return id


def _load(path):
    d = store.read(path)
    options, answer = d.get("options"), d.get("answer")
    if not isinstance(d.get("question"), str) or not store.finite(d.get("created")):
        return None
    if not isinstance(options, list) or not 1 <= len(options) <= 4 or not all(isinstance(o, str) for o in options):
        return None
    if answer is not None and (answer not in options or not store.finite(d.get("answered"))):
        return None
    cleaned = [plain(o, 24) for o in options]
    if not all(cleaned) or len(set(cleaned)) != len(options):
        return None
    return dict(d, id=path.stem, question=plain(d["question"], 300), detail=plain(d.get("detail", ""), 600),
                source=plain(d.get("source", ""), 40), options=cleaned, answer=plain(answer, 24) if answer else None)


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
