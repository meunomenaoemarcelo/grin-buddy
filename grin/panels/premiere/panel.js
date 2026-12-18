/* CEP 11 Chromium. No Node, network requests, HTML interpolation or executable review data. */
(function () {
    "use strict";
    const labels = GRIN_LABELS;
    const el = id => document.getElementById(id);
    const show = (id, value) => { el(id).textContent = value; };
    const status = value => show("status", value);
    let token = "", notes = [], busy = false;
    const plain = s => s.replace(/[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/g, " ").trim();

    function parse(doc) {
        if (!doc || !Array.isArray(doc.notes) || !doc.notes.length || doc.notes.length > 5000 ||
            typeof doc.video_name !== "string" || !plain(doc.video_name)) throw Error();
        return doc.notes.map(n => {
            if (!n || !Number.isFinite(n.t) || n.t < 0 || n.t > 1000000 ||
                typeof n.text !== "string" || n.text.length > 1000 || !plain(n.text)) throw Error();
            return {t: n.t, text: plain(n.text)};
        }).sort((a,b) => a.t - b.t);
    }

    // CEP's only script bridge takes source. Commands are fixed, with strictly limited
    // numeric arguments. Note text travels as hex UTF-16 units and is decoded as data.
    function call(method, payload) {
        if (!["bind","seek","begin","append","apply"].includes(method)) throw Error();
        let args = "";
        if (method !== "bind") {
            if (!/^\d+$/.test(token)) throw Error();
            args = '"' + token + '"';
        }
        if (method === "seek") {
            if (!Number.isFinite(payload)) throw Error();
            args += "," + String(payload);
        } else if (method === "append") {
            if (!/^[0-9a-f+:;.\-]+$/.test(payload)) throw Error();
            args += ',"' + payload + '"';
        }
        return new Promise((resolve, reject) => {
            window.__adobe_cep__.evalScript("GRINReviewPanel." + method + "(" + args + ")", result => {
                if (!result || result === "error" || result === "EvalScript error.") reject(Error());
                else resolve(result);
            });
        });
    }

    function update() {
        el("pick").disabled = busy;
        el("bind").disabled = busy || !notes.length;
        el("apply").disabled = busy || !token;
    }
    async function perform(action) {
        if (busy) return;
        busy = true;
        update();
        try { await action(); }
        catch (err) {
            token = "";
            show("target", "");
            status(labels.error);
        } finally {
            busy = false;
            update();
        }
    }
    async function bind() {
        const info = (await call("bind")).split("|");
        if (info.length !== 4 || !/^\d+$/.test(info[0])) throw Error();
        token = info[0];
        show("target", labels.target + " · " + plain(decodeURIComponent(info[1])) + " / " +
            plain(decodeURIComponent(info[2])) + " · " + info[3] + " fps");
        status(labels.ready);
    }

    function render() {
        show("notes", "");
        show("count", notes.length || "");
        for (const note of notes) {
            const button = document.createElement("button"), time = document.createElement("time");
            const ms = Math.round(note.t * 1000);
            time.textContent = Math.floor(ms / 60000) + ":" + ((ms % 60000) / 1000).toFixed(3).padStart(6, "0");
            button.appendChild(time);
            button.appendChild(document.createTextNode(note.text));
            button.onclick = () => perform(async () => {
                if (!token || await call("seek", note.t) !== "ok") throw Error();
                status(labels.ready);
            });
            el("notes").appendChild(button);
        }
    }
    async function read(file) {
        token = "";
        notes = [];
        show("source", "");
        show("target", "");
        try {
            if (file.size > 16 * 1024 * 1024 || file.name.toLowerCase() !== "review.json") throw Error();
            const doc = JSON.parse(await file.text());
            notes = parse(doc);
            show("source", labels.source + " · " + plain(doc.video_name).slice(0, 250));
        } catch (err) {
            render();
            status(labels.invalid);
            return;
        }
        render();
        await bind();
    }
    async function add() {
        status(labels.progress);
        if (await call("begin") !== "ok") throw Error();
        let chunk = "";
        for (const note of notes) {
            let row = note.t + ":";
            for (let i = 0; i < note.text.length; i++)
                row += note.text.charCodeAt(i).toString(16).padStart(4, "0");
            if (chunk.length + row.length > 23000) {
                if (await call("append", chunk) !== "ok") throw Error();
                chunk = "";
            }
            chunk += (chunk ? ";" : "") + row;
        }
        if (await call("append", chunk) !== "ok") throw Error();
        const result = (await call("apply")).split("|");
        if (result[0] === "cancel" || result[0] === "partial") status(labels[result[0]]);
        else if (result[0] === "added") status(labels.added + " · " + result[1] + " / " + labels.skipped + " · " + result[2]);
        else throw Error();
    }

    for (const key of ["pick","bind","apply"]) show(key, labels[key]);
    el("pick").onclick = () => el("file").click();
    el("file").onchange = () => {
        const file = el("file").files[0];
        el("file").value = "";
        if (file) perform(() => read(file));
    };
    el("bind").onclick = () => perform(bind);
    el("apply").onclick = () => perform(add);
    status(labels.empty);
    update();
}());
