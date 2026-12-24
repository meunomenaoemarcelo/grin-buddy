"use strict";
const $ = id => document.getElementById(id);
// The words come from i18n.py through /words.js, already in the person's language.
const tr = (name, ...values) => WORDS[name].replace(/\{(\d)\}/g, (_, i) => values[i]);
document.documentElement.lang = WORDS.lang;
for (const e of document.querySelectorAll("[data-w]")) e.textContent = tr(e.dataset.w);
for (const e of document.querySelectorAll("[data-title]")) e.title = tr(e.dataset.title);
$("text").placeholder = tr("write");
for (const e of document.querySelectorAll("[data-aria]")) e.setAttribute("aria-label", tr(e.dataset.aria));
// The address carries the key of this session and the video: #key/video.
const [KEY, VIDEO] = location.hash.slice(1).split("/");
const mediaUrl = (id, v) => `/media/${id}/${v}?key=${KEY}`;
const text = $("text");
// editing = {id, text} of the comment being edited; ticket = last video switch; key = a send not confirmed yet.
// point and end = the commented range, in SOURCE time (the finished video). Its place in the cut lives in editor.js.
let tl = null, point = null, current = -1, editing = null, ticket = 0, key = null, saving = false;
let end = null, openOnly = false, focused = null, swapping = false, swappedAt = -1000;
let base = null, next = null;  // current version and new version; tl is the one on screen

const tc = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
const notify = (msg = "") => { $("notice").textContent = msg; };

async function api(url, body) {
  const r = await fetch(url, { headers: { "X-Grin-Key": KEY }, ...body && { method: "POST", body: JSON.stringify(body) } })
    .catch(() => { throw Error(tr("e_offline")); });
  const d = await r.json();
  if (!r.ok) throw Object.assign(Error(d.error || tr("e_failed")), { status: r.status });
  return d;
}

function blockAt(t) {
  let n = 0;
  t = Math.round(t * 100) / 100;  // hundredths, like the server
  tl.blocks.forEach(b => { if (t >= b.start) n = b.n; });
  return n;
}

function markList() {
  $("point").textContent = tc(point ?? sourceTime(pos)) + (end === null ? "" : `–${tc(end)}`);
  const n = blockAt(sourceTime(pos));
  if (n === current) return;
  current = n;
  document.querySelectorAll("[data-n]").forEach(e => e.classList.toggle("current", +e.dataset.n === n));
  if (!editing) document.querySelector(`.item[data-n="${n}"]`)?.scrollIntoView({ block: "nearest" });
}

// Where the comment lands in this version. From another version: the block with the same title; null if the block is gone.
function place(c) {
  if (c.version === tl.version) return { n: blockAt(c.t), t: c.t };
  const b = tl.blocks.find(b => b.title === c.block);
  return b ? { n: b.n, t: b.start } : null;
}

function goToComment(c) {
  const l = place(c), t = l && placeOf(l.t);
  pause(); if (t != null) seek(t + 0.0005); else if (l) notify(tr("gone"));
  focused = c.id;
  document.querySelectorAll(".comment").forEach(e => e.classList.toggle("focused", e.dataset.id === c.id));
  document.querySelector(".comment.focused")?.scrollIntoView({ block: "center" });
}

function stepComment(step) {
  const l = tl.comments.filter(c => c.state === "open").sort((a, b) => (place(a)?.t ?? 1e9) - (place(b)?.t ?? 1e9) || (a.id < b.id ? -1 : 1));
  if (!l.length) return notify(tr("none_open"));
  const i = l.findIndex(c => c.id === focused), t = sourceTime(pos);
  const near = step > 0 ? l.findIndex(c => (place(c)?.t ?? 1e9) >= t - 0.02) : l.findLastIndex(c => (place(c)?.t ?? 1e9) < t);
  const target = i >= 0 ? i + step : near < 0 ? (step > 0 ? 0 : l.length - 1) : near;
  const n = (target + l.length) % l.length;
  goToComment(l[n]); notify(tr("n_open", n + 1, l.length));
}

function comment(c) {
  const d = el("div", `comment ${c.state}${focused === c.id ? " focused" : ""}`); d.dataset.id = c.id;
  if (editing?.id === c.id) {
    const ta = el("textarea"); ta.rows = 3; ta.maxLength = 5000; ta.value = editing.text;
    ta.oninput = () => { editing.text = ta.value; keepEdit(); };
    const ac = el("div", "actions"), ok = el("button", "", tr("save")), nao = el("button", "", tr("cancel"));
    const commit = () => update(c, { text: ta.value });
    ok.onclick = commit;
    nao.onclick = () => { editing = null; keepEdit(); notify(); draw(); };
    ta.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); commit(); } if (e.key === "Escape") nao.onclick(); };
    ac.append(ok, nao); d.append(ta, ac);
    setTimeout(() => ta.focus());
    return d;
  }
  d.append(el("div", "txt", c.text));
  const proposal = tl === next && next.answers?.[c.id];
  const resp = proposal?.when > (c.reopened || 0) && (!proposal.rev || proposal.revision === (c.revision ?? null)) ? proposal : c.answer;
  if (resp) d.append(el("div", "answer", tr("changed", resp.text)));
  const ac = el("div", "actions");
  const b = (name, f) => { const x = el("button", "", name); x.onclick = f; ac.append(x); };
  const thisOne = c.version === tl.version, time = tc(c.t) + (c.t_end ? `–${tc(c.t_end)}` : "");
  if (thisOne) b(time, () => goToComment(c));
  else if (place(c)) b(tr("other_time", time), () => goToComment(c));
  else ac.append(el("span", "time", tr("other_time", time)));
  const decide = tl === next || c.version === next?.version;  // comments are closed only after accepting or rejecting
  if (!decide) b(c.state === "open" ? tr("resolved") : tr("reopen"), () => update(c, { state: c.state === "open" ? "resolved" : "open" }));
  if (!decide && c.state === "open" && (c.answer || !thisOne))
    b(tr("not_yet"), () => update(c, { not_yet: true, t: thisOne ? c.t : place(c)?.t ?? sourceTime(pos), ...(thisOne && c.t_end ? { t_end: c.t_end } : {}) }));
  b(tr("edit"), () => {
    if (isDirty()) return notify(tr("edit_first"));
    editing = { id: c.id, text: c.text, revision: c.revision }; draw();
  });
  b(tr("remove"), () => removeComment(c));
  d.append(ac);
  return d;
}

// An open edit survives closing the page, like a new comment does.
const keepEdit = () => isDirty()
  ? localStorage.setItem("editing:" + tl.id, JSON.stringify(editing))
  : localStorage.removeItem("editing:" + tl.id);

// Is there an open edit with text different from what is saved?
const isDirty = () => editing && tl.comments.some(c => c.id === editing.id && c.text !== editing.text);

function countOpen() {
  const o = [...$("videos").options].find(o => o.value === tl.id), n = tl.comments.filter(c => c.state === "open").length;
  $("pending").textContent = tr("open_n", n);
  if (o) o.textContent = tl.title + (n ? ` (${n})` : "");
}

function draw() {
  countOpen();
  const shown = tl.comments.filter(c => !openOnly || c.state === "open" || c.id === editing?.id);
  const placed = shown.filter(place).sort((a, b) => place(a).t - place(b).t);
  const orphans = shown.filter(c => !place(c));
  const pos = $("list").scrollTop;
  const blocks = tl.blocks.filter(b => !openOnly || placed.some(c => place(c).n === b.n));
  $("list").replaceChildren(...blocks.map(b => {
    const i = el("article", "item"); i.dataset.n = b.n;
    const h = el("h2"), bt = el("button");
    bt.append(el("span", "time", tc(b.start)), b.title);
    bt.onclick = () => { const t = placeOf(b.start); t === null ? notify(tr("block_gone")) : seek(t + 0.0005); };
    h.append(bt); i.append(h);
    if (b.idea) i.append(el("p", "", b.idea));
    if (b.speech) i.append(el("p", "speech", `“${b.speech}”`));
    placed.filter(c => place(c).n === b.n).forEach(c => i.append(comment(c)));
    return i;
  }));
  if (orphans.length) {
    const i = el("article", "item");
    i.append(el("h2", "", tr("old_blocks")), ...orphans.map(comment));
    $("list").append(i);
  }
  if (openOnly && !shown.length) $("list").append(el("p", "empty item", tr("nothing_open")));
  $("list").scrollTop = pos;
  pins();
  current = -1; mark();
}

async function update(c, data) {
  try {
    const revision = ("text" in data && editing?.id === c.id ? editing : c).revision ?? null;
    const fresh = await api(`/api/video/${tl.id}/comment`, { id: c.id, version: tl.version, revision, was: c.state, ...data });
    const { notice, ...saved } = fresh;
    // The person may have written more while this was being sent: that part stays open.
    const open = editing?.id === c.id, more = "text" in data && open && editing.text !== data.text;
    if (more) editing.revision = saved.revision;
    else if (open && ("text" in data || data.state === "deleted")) editing = null;
    if (!saved.t_end) delete c.t_end;
    if (!saved.answer) delete c.answer;
    Object.assign(c, saved); if (open) keepEdit(); notify(notice); draw();
    return true;
  } catch (e) {
    notify(tr("not_saved", e.message));
    if (e.status === 409) { const b = el("button", "", tr("reload")); b.onclick = () => location.reload(); $("notice").append(b); }
    return false;
  }
}

async function removeComment(c) {
  const before = c.state;
  if (!await update(c, { state: "deleted" })) return;
  const owner = tl.comments;  // the same list in both versions
  if (owner.includes(c)) owner.splice(owner.indexOf(c), 1);
  draw();
  const u = el("button", "", tr("undo"));
  u.onclick = async () => {
    u.disabled = true;
    if (tl.comments !== owner) return notify(tr("undo_other"));
    if (await update(c, { state: before }) && !tl.comments.includes(c)) { tl.comments.push(c); draw(); }
  };
  $("notice").replaceChildren(tr("removed"), u);
}

// The same moment in the other version: same block (by title) and same distance from its start.
function counterpart(t, from, to) {
  const b = from.blocks[blockAt(t)], i = from.blocks.filter(x => x.title === b.title).indexOf(b);
  const p = to.blocks.filter(x => x.title === b.title)[i];
  return { found: !!p, t: p ? Math.min(p.start + t - b.start, p.end - 0.05) : Math.min(t, to.duration - 0.05) };
}

// Resolves once the player has the requested frame. It sits behind the other one, so nothing shows too early.
function prepare(v, t) {
  return new Promise((ok, error) => {
    const limit = setTimeout(() => error(Error(tr("e_slow"))), 10000);
    const end = () => { clearTimeout(limit); let done = false; const x = () => { if (!done) { done = true; ok(); } }; v.requestVideoFrameCallback?.(x); setTimeout(x, 200); };
    const sync = () => { v.addEventListener("seeked", end, { once: true }); v.currentTime = t; };
    if (v.error) { clearTimeout(limit); return error(Error(tr("e_file"))); }
    v.readyState >= 1 ? sync() : v.addEventListener("loadedmetadata", sync, { once: true });
  });
}
// Comment markers on the ruler, where that moment sits in the cut.
function pins() {
  $("pins").replaceChildren(...tl.comments.filter(c => c.version === tl.version).flatMap(c => {
    const t = placeOf(c.t); if (t === null) return [];
    const p = el("button", `pin ${c.state}`);
    p.style.left = `${GUTTER + t * pps}px`;
    p.title = `${tc(c.t)} ${c.text}`;
    p.setAttribute("aria-label", tr("comment_at", tc(c.t)));
    p.onclick = () => { tab("notes"); goToComment(c); };
    return [p];
  }));
}

function showVersion() { currentClip = null; layer(picture()); }

// The bar for the new version.
function versionBar() {
  $("versions").hidden = !next && base.undo?.action !== "accept";
  $("flip").hidden = $("accept").hidden = $("reject").hidden = !next;
  $("revert").hidden = !!next || !base.undo;
  $("revert").textContent = tr("go_back");
  $("which").textContent = !next ? tr("new_accepted") : tl === next ? tr("see_new") : tr("see_old");
}

async function swap() {
  if (!next || swapping || performance.now() - swappedAt < 500) return;  // at most 2 switches per second
  if (saving || text.value.trim() || isDirty()) return notify(tr("before_swap"));
  if (drag || document.fullscreenElement) return;
  swapping = true;
  const other = tl === base ? 1 : 0, target = tl === base ? next : base, mine = ticket;
  const wasPlaying = playing, p = counterpart(sourceTime(pos), tl, target), there = placeOf(p.t, target) ?? Math.min(p.t, total(target.cut) / fpsOf(target));
  pause();
  try {
    const f = pairs[other].front;
    await prepare(f, Math.min(sourceTime(there, target), target.duration - 0.05));
    if (mine !== ticket) return;
    if (text.value.trim() || isDirty()) return notify(tr("before_swap"));
    tl = target; point = end = editing = null; clearIO(); picked.clear(); active = gap = null;
    side = other; pos = there; sounds.forEach(d => d.load("")); showVersion(); versionBar(); loadStrip(); draw(); controls(); drawTimeline(); paint(frameAt());
    notify(p.found ? "" : tr("no_block"));
    if (wasPlaying) play();
  } catch (e) {
    if (mine === ticket) notify(tr("e_version", e.message));
  } finally { swappedAt = performance.now(); swapping = false; }
}

async function decide(action) {
  if (saving || swapping) return;
  if (text.value.trim() || isDirty()) return notify(tr("before_decide"));
  saving = true;
  const now = sourceTime(pos), t = action === "accept" && tl === base ? counterpart(now, base, next).t : action === "reject" && tl === next ? counterpart(now, next, base).t : now;
  pause();
  try {
    await saveCuts();
    const id = tl.id, r = await api(`/api/video/${id}/decide`, { action, version: next?.version, current: base.version, decision: base.undo?.id });
    await load(id, t);
    notify(r.notice || { accept: tr("accepted"), revert: tr("undecided") }[action] || "");
    if (action === "reject") {
      const u = el("button", "", tr("undo")); u.onclick = () => decide("revert");
      $("notice").replaceChildren(tr("rejected"), u);
    }
  } catch (e) { notify(tr("e_no", e.message)); }
  saving = false;
}

// Before changing videos or deciding: the cut must be saved.
async function saveCuts() {
  for (const v of [base, next]) if (v?.dirty && !v.locked) { await saveCut(v); if (v.dirty && !v.locked) throw Error(tr("e_unsaved")); }
}

async function load(id, at) {
  const mine = ++ticket;
  await saveCuts();
  if (mine !== ticket) return;
  const fresh = await api(`/api/video/${id}`);
  if (mine !== ticket) return;  // another video was chosen meanwhile
  if (tl && (text.value.trim() || isDirty())) throw Error(tr("e_comment"));
  const r = JSON.parse(localStorage.getItem("draft:" + id) || "null");
  base = fresh; next = fresh.candidate && { ...fresh.candidate, id, comments: fresh.comments };
  tl = next && r?.version === next.version ? next : base;  // the draft returns to the version it was written in
  point = end = focused = null; editing = null; key = null; notify();
  pause(); clearIO(); picked.clear(); active = gap = null; copied = null;
  $("videos").value = id;
  pairs.forEach((d, i) => { const v = [base, next][i]; d.load(v ? mediaUrl(id, v.version) : ""); });
  sounds.forEach(d => d.load(""));
  for (const v of [base, next]) if (v) recoverCut(v);
  side = tl === next ? 1 : 0; pos = 0; showVersion(); versionBar(); fit(); loadStrip(); saveState();
  history.replaceState(null, "", `#${KEY}/${id}`);
  seek(at ? (placeOf(at) ?? 0) + 0.0005 : 0.5 / fps());
  if (r) {
    const same = !r.version || r.version === tl.version;
    text.value = r.text; point = same ? r.t : null; end = same ? r.end ?? null : null; tab("notes");
    notify(tr("draft_back") + (same ? "" : tr("draft_old")));
  }
  const ed = JSON.parse(localStorage.getItem("editing:" + id) || "null");
  if (ed && tl.comments.some(c => c.id === ed.id)) {
    const c = tl.comments.find(c => c.id === ed.id), changed = (ed.revision ?? null) !== (c.revision ?? null);
    editing = { ...ed, revision: c.revision }; tab("notes"); notify(changed ? tr("edit_old", c.text) : tr("edit_back"));
  }
  controls();
  draw();
  offerCut(tl);
}

$("point").onclick = () => { point = null; aimComment(); if (text.value.trim()) draft(); text.focus(); };

const draft = () => text.value.trim()
  ? localStorage.setItem("draft:" + tl.id, JSON.stringify({ text: text.value, t: point ?? sourceTime(pos), end, version: tl.version }))
  : localStorage.removeItem("draft:" + tl.id);
text.oninput = () => { if (!text.value.trim()) key = null; draft(); };
// The point of a comment: the range between in and out (I and O), or the frame at the playhead.
function aimComment() {
  if (point !== null) return;
  end = null;
  if (io.a !== null && io.b !== null) {
    const F = fps(), a = sourceTime((io.a + 0.5) / F), b = sourceTime((io.b - 0.5) / F);
    point = a; if (b > a + 0.0001) end = b;  // the last frame of the range, not the one after it
  } else point = sourceTime(pos);
  mark();
}
text.onfocus = () => { if (!tl) return; pause(); aimComment(); };
text.onblur = () => { if (!text.value.trim()) { point = end = null; if (tl) mark(); } };

text.onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("fresh").requestSubmit(); }
  if (e.key === "Escape") text.blur();
};
$("fresh").onsubmit = async e => {
  e.preventDefault();
  if (saving) return;
  if (!text.value.trim()) return text.focus();
  saving = $("send").disabled = true;
  key ??= crypto.randomUUID();
  const sent = text.value;
  try {
    const { notice, ...c } = await api(`/api/video/${tl.id}/comment`, { t: point ?? sourceTime(pos), t_end: end, text: sent, key, version: tl.version });
    const i = tl.comments.findIndex(x => x.id === c.id);
    i < 0 ? tl.comments.push(c) : tl.comments[i] = c;
    key = point = end = null;
    // The person may already be writing the next one.
    if (text.value === sent) { text.value = ""; text.blur(); } else aimComment();
    draft(); notify(notice || tr("saved")); draw();
  } catch (err) { if (text.value !== sent || err.status === 409) key = null; notify(tr("not_saved", err.message)); }
  saving = $("send").disabled = false;
};
const filterList = only => { openOnly = only; $("pending").setAttribute("aria-pressed", only); $("every").setAttribute("aria-pressed", !only); draw(); };
$("pending").onclick = () => filterList(true);
$("every").onclick = () => filterList(false);
$("flip").onclick = swap;
for (const a of ["accept", "reject", "revert"]) $(a).onclick = () => decide(a);
// Back at this window: tell the person if an agent delivered a new version while the page was open.
window.onfocus = async () => {
  const id = tl?.id, v = id && (await api("/api/videos").catch(() => [])).find(v => v.id === id);
  if (!v || tl.id !== id || !v.version || (v.version === base.version && v.candidate === (next?.version ?? null))) return;
  const b = el("button", "", tr("open")); b.onclick = () => load(id, sourceTime(pos)).catch(e => notify(tr("not_opened", e.message)));
  $("notice").replaceChildren(tr("has_new"), b);
};
document.onkeydown = e => {
  const where = e.target.tagName, k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  if (e.altKey && !e.ctrlKey && tl && (k === "ArrowDown" || k === "ArrowUp")) { e.preventDefault(); return stepComment(k === "ArrowDown" ? 1 : -1); }
  if (e.altKey || e.metaKey || !tl || swapping || /^(TEXTAREA|SELECT)$/.test(where) || where === "INPUT" && e.target.type !== "range") return;
  if (k === " " && where === "BUTTON" && e.target.matches(":focus-visible")) return;  // button focused with the keyboard: space presses the button
  if (k === "m" && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); tab("notes"); return text.focus(); }
  if (k === "v" && e.shiftKey && !e.ctrlKey) { e.preventDefault(); return e.repeat || swap(); }
  if (pressKey(e, k)) e.preventDefault();
};
// A mouse click does not keep focus on the button, so space plays the video next.
document.addEventListener("click", e => { if (e.detail > 0) e.target.closest("#bottom button, #transport button, #pins button, #list button, #filter button, #versions button, #tabs button, #sound, #zoom")?.blur(); }, true);

$("videos").onchange = e => {
  const back = msg => { e.target.value = tl?.id ?? ""; notify(msg); };
  if (saving) return back(tr("wait_save"));
  if (text.value.trim() || isDirty()) return back(tr("before_video"));
  const wanted = e.target.value;
  load(wanted).catch(x => { if (e.target.value === wanted) back(tr("not_opened", x.message)); });
};

async function list() {
  const vs = await api("/api/videos");
  $("videos").replaceChildren(...vs.map(v => new Option(v.title + (v.pending ? ` (${v.pending})` : ""), v.id)));
  if (tl) $("videos").value = tl.id;
  return vs;
}

// Add video: the person picks the file, gives a title and keeps using the page while the computer prepares it.
let choice = null, ready = null, timer = 0;
function panel(text, { title = false, pct, canOpen = false, close = tr("close") } = {}) {
  $("adding").hidden = false;
  $("file").textContent = text;
  $("label").hidden = $("begin").hidden = !title;
  $("bar").hidden = pct === undefined;
  if (pct == null) $("bar").removeAttribute("value"); else $("bar").value = pct;
  $("opennew").hidden = !canOpen;
  $("dismiss").textContent = close;
}
async function follow() {
  clearTimeout(timer);
  const d = await api("/api/add").catch(() => null);
  if (!d) { timer = setTimeout(follow, 4000); return; }
  if (choice) return;
  if (!d.state) { $("more").disabled = false; $("adding").hidden = true; return; }
  $("more").disabled = d.state === "working";
  if (d.state === "working") {
    panel(`${d.name}: ${d.stage}${d.pct ? ` ${d.pct}%` : ""}`, { pct: d.pct, close: tr("cancel") });
    timer = setTimeout(follow, 1500);
  } else if (d.state === "ready") {
    ready = d.id;
    await list().catch(() => {});
    panel(tr("add_ready", d.name, d.message || ""), { canOpen: true });
  } else panel(`${d.name}: ${d.stage}`);
}
$("more").onclick = async () => {
  $("more").disabled = true;
  notify(tr("pick"));
  try {
    const r = await api("/api/add", { action: "choose" });
    notify();
    if (!r.nothing) { choice = r; $("title").value = r.title; panel(r.file, { title: true, close: tr("cancel") }); $("title").select(); }
  } catch (e) { notify(tr("e_no", e.message)); }
  $("more").disabled = false;
};
$("adding").onsubmit = async e => {
  e.preventDefault();
  if (!choice || $("begin").disabled) return;
  $("begin").disabled = $("more").disabled = $("dismiss").disabled = true;
  try {
    await api("/api/add", { action: "create", key: choice.key, title: $("title").value });
    choice = null; notify(); await follow();
  } catch (x) { notify(tr("e_no", x.message)); $("more").disabled = false; }
  $("begin").disabled = $("dismiss").disabled = false;
};
$("dismiss").onclick = async () => {
  if (choice) { choice = null; $("adding").hidden = true; return follow(); }
  const cancelled = $("dismiss").textContent === tr("cancel");
  try { await api("/api/add", { action: cancelled ? "cancel" : "clear" }); }
  catch (e) { return notify(tr("e_no", e.message)); }
  if (cancelled) { $("file").textContent = tr("canceling"); return; }
  $("adding").hidden = true;
};
$("opennew").onclick = async () => {
  if (saving || text.value.trim() || (tl && isDirty())) return notify(tr("before_video"));
  try { await load(ready); $("dismiss").onclick(); } catch (e) { notify(tr("not_opened", e.message)); }
};

// Called at the end of editor.js, once both files are loaded.
async function boot() {
  follow();
  const vs = await list();
  if (!vs.length) return notify(tr("no_videos"));
  const id = vs.some(v => v.id === VIDEO) ? VIDEO : vs[0].id;
  $("videos").value = id;
  await load(id);
}