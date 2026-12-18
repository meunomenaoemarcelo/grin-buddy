// ES3, Premiere Pro 2022. All code lives here. Transport fields are numbers and hex.
var GRINReviewPanel = (function () {
    var ticks = 254016000000, target = null, pending = null;
    function bind() {
        target = null;
        pending = null;
        var p = app.project, s = p && p.activeSequence;
        if (!s || !p.documentID || !s.sequenceID || !(Number(s.timebase) > 0) || !(Number(s.end) > 0)) return "error";
        target = {project:p.documentID, sequence:s.sequenceID, base:Number(s.timebase), end:Number(s.end),
                  token:String(new Date().getTime()) + String(Math.floor(Math.random() * 1000000))};
        return target.token + "|" + encodeURIComponent(p.name) + "|" + encodeURIComponent(s.name)
            + "|" + (ticks / target.base).toFixed(3);
    }
    function current(token) {
        var p = app.project, s = p && p.activeSequence;
        if (s && target && token === target.token && p.documentID === target.project &&
            s.sequenceID === target.sequence && Number(s.timebase) === target.base &&
            Number(s.end) === target.end) return s;
        return null;
    }
    function frame(seconds) {
        return Math.round(seconds * ticks / target.base);
    }
    function seek(token, seconds) {
        var s = current(token);
        if (!s || !isFinite(seconds) || seconds < 0 || frame(seconds) * target.base >= target.end) return "error";
        return s.setPlayerPosition(String(frame(seconds) * target.base)) === false ? "error" : "ok";
    }
    function begin(token) {
        pending = null;
        if (!current(token)) return "error";
        pending = [];
        return "ok";
    }
    function append(token, encoded) {
        if (!pending || !current(token)) return "error";
        var rows = encoded.split(";"), i, j, pair, seconds, text, hex;
        for (i = 0; i < rows.length; i++) {
            pair = rows[i].split(":");
            seconds = Number(pair[0]);
            hex = pair[1];
            if (pair.length !== 2 || !isFinite(seconds) || seconds < 0 || seconds > 1000000 ||
                !hex || hex.length > 4000 || hex.length % 4 || !/^[0-9a-f]+$/.test(hex) ||
                pending.length >= 5000) {
                pending = null;
                return "error";
            }
            text = "";
            for (j = 0; j < hex.length; j += 4) text += String.fromCharCode(parseInt(hex.substr(j, 4), 16));
            pending.push({seconds:seconds, text:text});
        }
        return "ok";
    }
    function apply(token) {
        var s = current(token), rows = pending, i, f, m, item;
        pending = null;
        if (!s || !rows || !rows.length) return "error";
        var markers = s.markers, count = markers.numMarkers, occupied = {}, byFrame = {}, batch = [], skipped = 0;
        m = count ? markers.getFirstMarker() : null;
        for (i = 0; i < count; i++) {
            if (!m || !isFinite(Number(m.start.seconds))) return "error";
            occupied[frame(m.start.seconds)] = true;
            if (i + 1 < count) m = markers.getNextMarker(m);
        }
        for (i = 0; i < rows.length; i++) {
            f = frame(rows[i].seconds);
            if (occupied[f] || f * target.base >= target.end) { skipped++; continue; }
            if (!byFrame[f]) {
                byFrame[f] = {at:f * target.base / ticks, lines:[]};
                batch.push(byFrame[f]);
            }
            byFrame[f].lines.push(rows[i].text);
        }
        if (batch.length) {
            if (!confirm(app.project.name + " / " + s.name + "\n" + "@confirm@" + " (" + batch.length + ")\n"
                         + batch[0].lines[0].slice(0, 100), true)) return "cancel";
            if (!current(token) || markers.numMarkers !== count) return "error";
            try {
                for (i = 0; i < batch.length; i++) {
                    item = batch[i];
                    m = markers.createMarker(item.at);
                    if (!m) return "partial";
                    m.name = "GRIN " + (i + 1);
                    m.comments = item.lines.join("\r");
                }
            } catch (err) {
                return "partial";
            }
        }
        return "added|" + batch.length + "|" + skipped;
    }
    return {bind:bind, seek:seek, begin:begin, append:append, apply:apply};
}());
