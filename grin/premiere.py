"""Export a standalone ES3 script. Premiere only sees review times and plain text."""
import json
from pathlib import Path
import stat
from tempfile import NamedTemporaryFile

from grin import cartridge, i18n, safety, store

# Premiere's marker API takes seconds. Sequence.end, timebase and the playhead use ticks.
_SCRIPT = r"""
(function (rows, msg) {
    var ticks = 254016000000;
    var seq = app.project && app.project.activeSequence;
    var base = seq && Number(seq.timebase), end = seq && Number(seq.end);
    if (!seq || !(base > 0 && end > 0 && isFinite(base) && isFinite(end))) {
        alert(msg.no_sequence);
        return;
    }
    var id = seq.sequenceID, markers = seq.markers, occupied = {};
    var count = markers.numMarkers, m = count ? markers.getFirstMarker() : null;
    var i, f, batch = [], group, skipped = 0;
    for (i = 0; i < count; i++) {
        if (!m || !isFinite(Number(m.start.seconds))) {
            alert(msg.failed);
            return;
        }
        occupied[Math.round(m.start.seconds * ticks / base)] = true;
        if (i + 1 < count) m = markers.getNextMarker(m);
    }
    for (i = 0; i < rows.length; i++) {
        f = Math.round(rows[i][0] * ticks / base);
        if (occupied[f] || f * base >= end) {
            skipped++;
        } else {
            if (!group || group.frame !== f) {
                group = {frame: f, lines: []};
                batch.push(group);
            }
            group.lines.push(rows[i][1]);
        }
    }
    var summary = seq.name + " (" + (ticks / base).toFixed(3) + " fps)\n" +
                  msg.skipped + ": " + skipped;
    if (!batch.length) {
        alert(summary);
        return;
    }
    if (!confirm(summary + "\n" + msg.confirm + " (" + batch.length + ")\n" +
                 batch[0].lines[0].slice(0, 100), true)) return;
    var active = app.project.activeSequence;
    if (!active || active.sequenceID !== id || Number(active.timebase) !== base ||
        Number(active.end) !== end || active.markers.numMarkers !== count) {
        alert(msg.changed);
        return;
    }
    var added = 0;
    try {
        for (i = 0; i < batch.length; i++) {
            group = batch[i];
            m = markers.createMarker(group.frame * base / ticks);
            if (!m) throw new Error();
            m.name = "GRIN " + (i + 1);
            m.comments = group.lines.join("\r");
            added++;
        }
    } catch (err) {
        alert(msg.failed + "\n" + msg.added + ": " + added);
        return;
    }
    if (confirm(msg.added + ": " + added + "\n" + msg.go, true))
        seq.setPlayerPosition(String(batch[0].frame * base));
})("""


def _rows(notes):
    if not isinstance(notes, list) or not 1 <= len(notes) <= 5000:
        raise ValueError(i18n.t("pp_invalid"))
    rows = []
    for note in notes:
        if not isinstance(note, dict):
            raise ValueError(i18n.t("pp_invalid"))
        seconds, text = note.get("t"), note.get("text")
        if not store.finite(seconds) or not 0 <= seconds <= 1e6:
            raise ValueError(i18n.t("pp_invalid"))
        if not isinstance(text, str) or len(text) > 1000 or not safety.plain(text):
            raise ValueError(i18n.t("pp_invalid"))
        rows.append([float(seconds), safety.plain(text)])
    return sorted(rows, key=lambda pair: pair[0])


def export(folder: Path, notes: list[dict]) -> Path:
    """Create a new local script without launching Adobe or replacing any previous export."""
    folder = cartridge.local(str(folder))
    if ".." in folder.parts:
        raise ValueError(i18n.t("pp_invalid"))
    for path in (*reversed(folder.parents), folder):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(i18n.t("pp_invalid"))
    messages = {key[3:]: i18n.t(key) for key in i18n.WORDS if key.startswith("pp_")}
    # ASCII JSON literals are ES3-safe even for Unicode line separators and quotes.
    data = json.dumps(_rows(notes), allow_nan=False, indent=1).replace("#", r"\u0023")
    script = _SCRIPT + data + ", " + json.dumps(messages) + ");\n"
    with NamedTemporaryFile("w", encoding="ascii", dir=folder, prefix="GRIN-Premiere-", suffix=".jsx",
                            delete=False) as output:
        output.write(script)
        return Path(output.name)
