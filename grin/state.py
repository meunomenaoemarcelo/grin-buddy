"""What an agent needs to know right now, in one read."""
from grin import asks, cartridge, progress, review


def snapshot():
    now, project, last = cartridge.active(), None, review.latest()
    if now:
        d = now[1]
        current = cartridge.current_project(d)
        project = dict(name=d["name"], folder=d["folder"], current_file=str(current) if current else None,
                       stopped=d["stopped"], next=d["next"], decisions=d["decisions"][-10:])
    if last:
        last = dict(video=last.get("video"), created=last.get("created"), notes=len(last.get("notes", [])),
                    folder=last["folder"])
    return dict(jobs=progress.items(), project=project, last_review=last,
                questions=[dict(id=q["id"], question=q["question"]) for q in asks.pending()])


def job(j):
    line = f"- {j['state']}{' (stopped reporting)' if j['stale'] else ''}: {j['name']}"
    if j["pct"] is not None:
        line += f" {j['pct']:.0f}%"
    if j["eta"] and j["state"] == "running":
        line += f", about {progress.duration(j['eta'])} left"
    return line + (f" ({j['step']})" if j["step"] else "")


def text():
    s = snapshot()
    p, r = s["project"], s["last_review"]
    out = ["## Jobs", *(map(job, s["jobs"]) if s["jobs"] else ["- none"]), "", "## Project"]
    if p:
        out += [f"- name: {p['name']}", f"- folder: {p['folder']}",
                f"- current file: {p['current_file'] or 'none found'}",
                f"- stopped at: {p['stopped'] or 'not written'}", f"- next: {p['next'] or 'not written'}"]
        out += [f"- decided ({x['when'][:10]}): {x['text']}" for x in p["decisions"]]
    else:
        out.append("- no cartridge inserted")
    out += ["", "## Last review", f"- {r['notes']} notes on {r['video']} ({r['folder']})" if r else "- none"]
    if s["questions"]:
        out += ["", "## Waiting for the person", *(f"- {q['id']}: {q['question']}" for q in s["questions"])]
    return "\n".join(out)
