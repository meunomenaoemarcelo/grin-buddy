"""What an agent needs to know right now, in one read."""
from grin import asks, cartridge, progress, review
from grin.safety import no_controls, plain


def snapshot():
    now, project, last = cartridge.active(), None, review.latest()
    if now:
        d = now[1]
        current = cartridge.current_project(d)
        project = dict(name=d["name"], folder=d["folder"], current_file=str(current) if current else None,
                       stopped=d["stopped"], next=d["next"], decisions=d["decisions"][-10:])
    if last:
        notes = len(last["notes"]) if isinstance(last.get("notes"), list) else 0
        last = dict(video=last.get("video"), created=last.get("created"), notes=notes, folder=last["folder"])
    return dict(jobs=progress.items(), project=project, last_review=last,
                questions=[dict(id=q["id"], question=q["question"]) for q in asks.pending()])


def job(j):
    line = f"- [untrusted] {j['state']}{' (stopped reporting)' if j['stale'] else ''}: {plain(j['name'])}"
    if j["pct"] is not None:
        line += f" {j['pct']:.0f}%"
    if j["eta"] and j["state"] == "running":
        line += f", about {progress.duration(j['eta'])} left"
    return line + (f" ({plain(j['step'])})" if j["step"] else "")


def _path(value):
    """Escape unsafe characters without changing spaces in filenames."""
    return "".join(c if no_controls(c) else ascii(c)[1:-1] for c in str(value))


def text():
    s = snapshot()
    p, r = s["project"], s["last_review"]
    out = ["## Jobs", *(map(job, s["jobs"]) if s["jobs"] else ["- none"]), "", "## Project"]
    if p:
        out += [f"- name: {plain(p['name'])}", f"- folder: {_path(p['folder'])}",
                f"- current file: {_path(p['current_file'] or 'none found')}",
                f"- stopped at: {plain(p['stopped'] or 'not written')}", f"- next: {plain(p['next'] or 'not written')}"]
        out += [f"- decided ({plain(x['when'][:10])}): {plain(x['text'])}" for x in p["decisions"]]
    else:
        out.append("- no cartridge inserted")
    out += ["", "## Last review", f"- {r['notes']} notes on {_path(r['video'])} ({_path(r['folder'])})" if r else "- none"]
    if s["questions"]:
        out += ["", "## Waiting for the person", *(f"- [untrusted] {plain(q['id'])}: {plain(q['question'])}" for q in s["questions"])]
    return "\n".join(out)
