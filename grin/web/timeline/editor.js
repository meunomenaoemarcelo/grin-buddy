"use strict";
// The Timeline editor: tracks, clips, tools and the player that shows the cut.
// Everything is in frames of the finished video. `pos` is the place in the cut, in seconds. "Source" is time in the finished video.
// Loaded after app.js, which handles comments, versions and videos.

const GUTTER = 132, RULER = 26, THUMB_W = 96, THUMB_H = 54, THUMB_COLS = 30;
const T = { v: tr("t_v"), a: tr("t_a"), b: tr("t_b"), n: tr("t_n"), r: tr("t_r"), c: tr("t_c"), y: tr("t_y") };
let pos = 0, playing = false, rate = 1, looping = false, pps = 20, tool = "v", snap = true, link = true;
let io = { a: null, b: null }, picked = new Set(), active = null, gap = null, guide = null, copied = null;
let drag = null;  // drag in progress

const seq = () => tl.cut;
const fpsOf = v => { const [a, b] = (v.fps || "24/1").split("/"); return a / (b || 1); };
const fps = () => fpsOf(tl);
const sourceFrames = () => Math.max(1, Math.round(tl.duration * fps()));
const endOf = c => c.start + c.dur;
const newId = () => crypto.randomUUID().replace(/-/g, "").slice(0, 12);
const clone = x => JSON.parse(JSON.stringify(x));
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const track = id => seq().tracks.find(f => f.id === id);
const unlocked = c => !track(c.track).lock;
const frameAt = (t = pos) => Math.floor(t * fps() + 0.01);
const total = (s = seq()) => s.clips.reduce((m, c) => Math.max(m, endOf(c)), 0);
const tcq = q => { const F = Math.round(fps()), n = Math.max(0, Math.round(q)), s = Math.floor(n / F), d = x => String(x).padStart(2, "0"); return `${d(Math.floor(s / 3600))}:${d(Math.floor(s / 60) % 60)}:${d(s % 60)}:${d(n % F)}`; };

// ---- From cut to source and back.
const audible = (s, letter) => { const solo = s.tracks.some(f => f.id[0] === letter && f.solo); return s.tracks.filter(f => f.id[0] === letter && !f.hidden && !f.mute && (!solo || f.solo)); };
// Video tracks in screen order: the first one covers the others.
const topmost = (q, s = seq()) => { for (const f of audible(s, "V")) { const c = s.clips.find(c => c.track === f.id && c.kind === "media" && !c.off && q >= c.start && q < endOf(c)); if (c) return c; } return null; };
const sourceOf = (c, t, F) => c.speed ? (c.source + (t * F - c.start) * c.speed) / F : (c.source + 0.5) / F;
// Source time on screen at t. With no picture: the nearest earlier clip.
function sourceTime(t, v = tl) {
  const F = fpsOf(v), s = v.cut, q = Math.floor(t * F + 0.01), c = topmost(q, s);
  if (c) return clamp(sourceOf(c, t, F), 0, v.duration);
  const p = s.clips.filter(c => c.kind === "media" && c.track[0] === "V" && endOf(c) <= q).sort((a, b) => endOf(b) - endOf(a))[0];
  return p ? clamp((p.source + p.dur * p.speed) / F - 0.5 / F, 0, v.duration) : 0;
}
// Where a source time appears in the cut; null if that part was taken out.
function placeOf(t, v = tl) {
  const F = fpsOf(v), x = t * F, cs = v.cut.clips.filter(c => c.kind === "media" && c.track[0] === "V" && c.speed && !c.off).sort((a, b) => a.start - b.start);
  const c = cs.find(c => x >= c.source - 0.02 && x < c.source + c.dur * c.speed - 0.02) || cs.find(c => Math.abs(x - c.source - c.dur * c.speed) < 1.5 && x >= v.duration * F - 2);
  if (c) return (c.start + Math.max(0, x - c.source) / c.speed) / F;
  const still = v.cut.clips.find(c => c.kind === "media" && c.track[0] === "V" && !c.speed && !c.off && x >= c.source && x < c.source + 1);
  return still ? (still.start + 0.5) / F : null;
}

// ---- History and saving. Each change keeps a full copy of the cut: simple, with no hidden state.
const hist = () => tl.hist ??= { back: [], ahead: [] };
const snapshot = s => JSON.stringify([s.tracks, s.clips]);
function change(f, message) {
  if (drag) return;
  const before = snapshot(seq());
  f();
  record(before, message);
}
function record(before, message) {
  if (snapshot(seq()) === before) return drawTimeline();
  hist().back.push(before); if (hist().back.length > 300) hist().back.shift();
  hist().ahead = [];
  cutChanged(); if (message) notify(message);
}
function cutChanged() {
  const ids = new Set(seq().clips.map(c => c.id));
  picked = new Set([...picked].filter(i => ids.has(i))); if (!ids.has(active)) active = [...picked][0] ?? null;
  gap = null; queueSave(tl); drawTimeline(); controls(); pins(); resync();
}
function revert(forward) {
  if (drag) return;
  const from = forward ? hist().ahead : hist().back, to = forward ? hist().back : hist().ahead;
  if (!from.length) return notify(forward ? tr("no_redo") : tr("no_undo"));
  to.push(snapshot(seq())); [seq().tracks, seq().clips] = JSON.parse(from.pop());
  cutChanged(); notify(forward ? tr("redone") : tr("undone"));
}
let saveQueue = Promise.resolve();
function queueSave(v) { v.dirty = (v.dirty || 0) + 1; saveState(); clearTimeout(v.clock); v.clock = setTimeout(() => saveCut(v), 350); }
function saveState(txt) { $("saved").textContent = txt || (tl?.locked ? tr("unsaved") : tl?.dirty ? tr("saving") : tl?.cut.rev ? tr("cut_saved") : ""); }
function cutBody(v) { return { version: v.version, rev: v.cut.rev, tracks: v.cut.tracks, clips: v.cut.clips }; }
function saveCut(v) {
  clearTimeout(v.clock);
  return saveQueue = saveQueue.then(async () => {
    if (!v.dirty || v.locked || drag) { if (drag && v.dirty) v.clock = setTimeout(() => saveCut(v), 500); return; }
    const n = v.dirty;
    v.sent = snapshot(v.cut);
    try {
      const r = await api(`/api/video/${v.id}/cut`, cutBody(v));
      v.sent = null;
      v.cut.rev = r.rev; if (v.dirty === n) v.dirty = 0;
      localStorage.removeItem(cutKey(v)); if (v.recovered && n >= v.recovered.n) { v.recovered.drop(); v.recovered = null; }
      if (r.notice) notify(r.notice);
      saveState(); if (v.dirty) queueSave(v);
    } catch (e) {
      if (e.status === 409) {
        v.locked = true; saveState();
        const b = el("button", "", tr("reload")); b.onclick = () => location.reload();
        $("notice").replaceChildren(tr("conflict", e.message), b);
      } else { saveState(tr("retrying")); notify(tr("cut_failed", e.message)); clearTimeout(v.clock); v.clock = setTimeout(() => saveCut(v), 3000); }
    }
  });
}
// A browser drops a big request while the page closes, so the cut also stays in this browser until the server has it.
const cutKey = v => `cut:${v.id}:${v.version}`;
const asideKey = v => `cut-aside:${v.id}:${v.version}`;  // cuts that another window overtook, until the person decides
const aside = v => JSON.parse(localStorage.getItem(asideKey(v)) || "[]");
const setAside = (v, l) => l.length ? localStorage.setItem(asideKey(v), JSON.stringify(l)) : localStorage.removeItem(asideKey(v));
function recoverCut(v) {
  const kept = JSON.parse(localStorage.getItem(cutKey(v)) || "null"), here = same(v.cut);
  if (!kept) return;
  // Nobody else changed it: the server is where this page left it, or got only the request before the last one.
  const mine = kept.rev === v.cut.rev || kept.sent && here === same({ tracks: kept.sent[0], clips: kept.sent[1] });
  if (here !== same(kept)) {
    if (mine) { v.cut.tracks = kept.tracks; v.cut.clips = kept.clips; queueSave(v); return notify(tr("cut_back")); }  // the copy goes when the server has it
    try { setAside(v, [...aside(v), { id: newId(), tracks: kept.tracks, clips: kept.clips }]); } catch { return; }  // no room: it stays where it is
  }
  localStorage.removeItem(cutKey(v));
}
// Has a place of its own on the page, so no other notice hides it.
function offerCut(v) {
  const kept = aside(v).at(-1); $("offer").replaceChildren(); if (!kept) return;
  const a = el("button", "", tr("recover")), b = el("button", "", tr("discard"));
  // By name: another window may have set one more aside meanwhile.
  const drop = () => { setAside(v, aside(v).filter(x => x.id !== kept.id)); if (v === tl) offerCut(v); };
  a.onclick = () => {
    if (v !== tl || drag) return;
    const before = snapshot(v.cut);
    v.cut.tracks = kept.tracks; v.cut.clips = kept.clips; record(before, tr("cut_back"));
    // The copy only goes once the server has this very cut; "Undo" returns to the other window's cut.
    v.dirty ? v.recovered = { n: v.dirty, drop } : drop();
    $("offer").replaceChildren();
  };
  b.onclick = drop;
  $("offer").append(tr("cut_other"), a, b);
}
// The cut as text, with no regard to the order of the fields.
function same(s) { const f = o => Object.keys(o).sort().map(k => [k, o[k]]); return JSON.stringify([s.tracks.map(f), s.clips.map(f).sort((a, b) => JSON.stringify(a) < JSON.stringify(b) ? -1 : 1)]); }
addEventListener("pagehide", () => {
  for (const v of [base, next]) if (v?.dirty) {
    try { localStorage.setItem(cutKey(v), JSON.stringify({ ...cutBody(v), sent: v.sent && JSON.parse(v.sent) })); } catch { /* no room: the request below may still work */ }
    if (!v.locked) fetch(`/api/video/${v.id}/cut`, { method: "POST", keepalive: true, headers: { "X-Grin-Key": KEY }, body: JSON.stringify(cutBody(v)) }).catch(() => {});
  }
});

// ---- Clip operations (no drawing). Valid inside change() or a drag.
const onTrack = id => seq().clips.filter(c => c.track === id).sort((a, b) => a.start - b.start);
const linkedTo = c => c.group && link ? seq().clips.filter(x => x.group === c.group && unlocked(x)) : [c];
function trimHead(c, d) { c.start += d; c.dur -= d; c.source = Math.round((c.source + d * c.speed) * 1e4) / 1e4; c.fadeIn = Math.min(c.fadeIn, c.dur); c.fadeOut = Math.min(c.fadeOut, c.dur); c.dissolve = Math.min(c.dissolve, c.dur); }
function trimTail(c, dur) { c.dur = dur; c.fadeIn = Math.min(c.fadeIn, dur); c.fadeOut = Math.min(c.fadeOut, dur); c.dissolve = Math.min(c.dissolve, dur); }
// Splits the clip at q (inside it). Returns the right half.
function split(c, q, groups) {
  if (q <= c.start || q >= endOf(c)) return null;
  const d = { ...c, id: newId() };
  trimHead(d, q - c.start); d.fadeIn = d.dissolve = 0; trimTail(c, q - c.start); c.fadeOut = 0;
  if (c.group) { if (!groups.has(c.group)) groups.set(c.group, newId()); d.group = groups.get(c.group); }
  seq().clips.push(d);
  return d;
}
// Clears [a, b) on a track: whatever was there is overwritten.
function clearRange(id, a, b, groups = new Map()) {
  for (const c of onTrack(id)) {
    if (endOf(c) <= a || c.start >= b) continue;
    if (c.start >= a && endOf(c) <= b) { seq().clips.splice(seq().clips.indexOf(c), 1); continue; }
    if (c.start < a && endOf(c) > b) { split(c, b, groups); trimTail(c, a - c.start); c.fadeOut = 0; }
    else if (c.start < a) { trimTail(c, a - c.start); c.fadeOut = 0; }
    else { trimHead(c, b - c.start); c.fadeIn = c.dissolve = 0; }
  }
}
// Pushes (d > 0) or pulls (d < 0) everything that starts at `from` or later, on every unlocked track. Pulling never overlaps.
function ripple(from, d, except = new Set()) {
  if (!d) return;
  for (const f of seq().tracks) {
    if (f.lock) continue;
    const cs = onTrack(f.id), later = cs.filter(c => c.start >= from && !except.has(c.id));
    if (!later.length) continue;
    const before = cs.filter(c => c.start < later[0].start && !later.includes(c)).reduce((m, c) => Math.max(m, endOf(c)), 0);
    const x = d < 0 ? -Math.min(-d, later[0].start - before) : d;
    later.forEach(c => c.start += x);
  }
}
function takeOut(ids, close) {
  const cs = seq().clips.filter(c => ids.has(c.id) && unlocked(c));
  seq().clips = seq().clips.filter(c => !cs.includes(c));
  if (!close) return;
  const gaps = [];
  for (const c of cs.sort((a, b) => a.start - b.start)) { const u = gaps.at(-1); u && c.start <= u[1] ? u[1] = Math.max(u[1], endOf(c)) : gaps.push([c.start, endOf(c)]); }
  for (const [a, b] of gaps.reverse()) ripple(b, a - b);
}
function takeRange(a, b, close) {
  const g = new Map();
  seq().tracks.forEach(f => f.lock || clearRange(f.id, a, b, g));
  if (close) ripple(b, a - b);
}
const nextOf = c => onTrack(c.track).find(x => x.start >= endOf(c) && x !== c);
const prevOf = c => onTrack(c.track).filter(x => endOf(x) <= c.start && x !== c).at(-1);
// Trims one edge of every clip in cs. mode: v = free (uses the gap; with no gap, pushes the rest),
// b = the rest always follows, n = moves the cut between two clips, r = changes the speed.
function trimEdge(cs, edge, d, mode) {
  const N = sourceFrames(), endBefore = Math.max(...cs.map(endOf)), ids = new Set(cs.map(c => c.id));
  const media = c => c.kind === "media" && c.speed;
  if (mode === "n") {
    const couples = cs.map(c => edge === "o" ? [c, nextOf(c)] : [prevOf(c), c]).filter(([a, b]) => a && b && endOf(a) === b.start);
    if (!couples.length) return 0;
    for (const [a, b] of couples) {
      d = Math.min(d, b.dur - 1, media(a) ? Math.floor((N - a.source) / a.speed + 1e-6) - a.dur : 1e9);
      d = Math.max(d, 1 - a.dur, media(b) ? -Math.floor(b.source / b.speed + 1e-6) : -b.start);
    }
    for (const [a, b] of couples) { trimTail(a, a.dur + d); trimHead(b, d); }
    return d;
  }
  if (edge === "o") {
    for (const c of cs) {
      d = Math.max(d, 1 - c.dur);
      if (mode === "r" && media(c)) d = clamp(d, Math.ceil(c.dur * c.speed / 10) - c.dur, Math.floor(c.dur * c.speed / 0.1) - c.dur);
      else if (media(c)) d = Math.min(d, Math.floor((N - c.source) / c.speed + 1e-6) - c.dur);
    }
    if (!d) return 0;
    if (mode === "b" && d > 0) ripple(endBefore, d, ids);
    else if (d > 0) {
      const missing = Math.max(0, ...cs.map(c => { const p = nextOf(c); return p ? endOf(c) + d - p.start : 0; }));
      if (missing > 0) ripple(endBefore, missing, ids);
    }
    for (const c of cs) { if (mode === "r" && media(c)) c.speed = Math.round(c.speed * c.dur / (c.dur + d) * 1e4) / 1e4; trimTail(c, c.dur + d); if (media(c)) c.speed = Math.min(c.speed, Math.floor((N - c.source) / c.dur * 1e4) / 1e4 || c.speed); }
    if (mode === "b" && d < 0) ripple(endBefore, d, ids);  // there is room to pull only after shrinking
    return d;
  }
  for (const c of cs) {
    d = Math.min(d, c.dur - 1);
    if (mode === "r" && media(c)) d = clamp(d, -c.start, c.dur - Math.ceil(c.dur * c.speed / 10));
    else d = Math.max(d, media(c) ? -Math.floor(c.source / c.speed + 1e-6) : mode === "b" ? -1e9 : -c.start);
  }
  if (!d) return 0;
  if (mode === "r") {
    for (const c of cs) { const a = prevOf(c); if (a) d = Math.max(d, endOf(a) - c.start); }
    for (const c of cs) { const v = media(c) ? clamp(c.speed * c.dur / (c.dur - d), .1, 10) : c.speed; c.start += d; c.dur -= d; c.speed = Math.round(v * 1e4) / 1e4; }
    return d;
  }
  // To the left: first take the free gap; the remainder grows by pushing the rest to the right.
  const room = d < 0 && mode === "v" ? Math.min(-d, ...cs.map(c => c.start - (prevOf(c) ? endOf(prevOf(c)) : 0))) : 0;
  const missing = mode === "b" ? -d : d < 0 ? -d - room : 0;
  if (missing > 0) ripple(endBefore, missing, ids);
  for (const c of cs) { const start = c.start; trimHead(c, d); c.start = mode === "b" ? start : d > 0 ? start + d : start - room; }
  if (missing < 0) ripple(endBefore, missing, ids);
  return d;
}

// ---- Commands.
const pick = (ids, a) => { picked = new Set(ids); active = a ?? [...picked][0] ?? null; gap = null; markPicked(); controls(); };
const sel = () => seq().clips.filter(c => picked.has(c.id));
const underHead = q => seq().clips.filter(c => unlocked(c) && q > c.start && q < endOf(c));
function cutHere(all) {
  const q = frameAt(), here = underHead(q), s = here.filter(c => picked.has(c.id)), cs = all || !s.length ? here : s;
  if (!cs.length) return notify(tr("at_cut"));
  change(() => { const g = new Map(); cs.forEach(c => split(c, q, g)); }, tr("did_cut"));
}
function deletePicked(close) {
  if (gap) return closeGap(gap);
  if (io.a !== null && io.b !== null && !picked.size) return change(() => { takeRange(io.a, io.b, close); clearIO(); }, close ? tr("range_closed") : tr("range_out"));
  if (!picked.size) return notify(tr("pick_clip"));
  change(() => takeOut(picked, close), close ? tr("clip_closed") : tr("clip_out"));
}
function closeGap(v) { change(() => ripple(v.b, v.a - v.b), tr("gap_closed")); }
// Q and W: from the previous cut to the playhead, or from the playhead to the next cut, with the rest following.
function trimTo(before) {
  const q = frameAt(), c = sel().find(c => underHead(q).includes(c)) || underHead(q).sort((a, b) => (a.track !== "V1") - (b.track !== "V1"))[0];
  if (!c) return notify(tr("at_edge"));
  change(() => { trimEdge(linkedTo(c), before ? "i" : "o", before ? q - c.start : q - endOf(c), "b"); if (before) goToFrame(c.start); }, tr("trimmed"));
}
function duplicate() { copy(); paste(); }
function copy() { const s = sel(); if (!s.length) return notify(tr("pick_first")); const a = Math.min(...s.map(c => c.start)); copied = s.map(c => ({ ...c, start: c.start - a })); notify(tr("copied", s.length)); }
function paste(insert) {
  if (!copied) return notify(tr("no_copy"));
  const q = frameAt(), g = new Map(), ns = copied.filter(c => track(c.track) && !track(c.track).lock).map(c => ({ ...c, id: newId(), start: c.start + q, group: c.group && (g.get(c.group) || g.set(c.group, newId()).get(c.group)) }));
  if (!ns.length) return notify(tr("track_locked"));
  const b = Math.max(...ns.map(endOf));
  change(() => {
    const k = new Map();
    if (insert) { underHead(q).forEach(c => split(c, q, k)); ripple(q, b - q); }
    ns.forEach(c => clearRange(c.track, c.start, endOf(c), k)); seq().clips.push(...ns); picked = new Set(ns.map(c => c.id)); active = ns[0].id; goToFrame(b);
  }, tr("pasted"));
}
function linkPicked() {
  const s = sel(); if (!s.length) return notify(tr("pick_first"));
  const together = s.some(c => c.group && seq().clips.some(x => x !== c && x.group === c.group));
  change(() => {
    if (together) { const gs = new Set(s.map(c => c.group)); seq().clips.forEach(c => { if (c.group && gs.has(c.group)) c.group = ""; }); }
    else { const g = newId(); s.forEach(c => c.group = g); }
  }, together ? tr("unlinked") : tr("linked"));
}
function toggleOff() { const s = sel(); if (s.length) change(() => { const x = !s[0].off; s.forEach(c => c.off = x); }); }
// Text and "insert" are placeholder clips: they show where something goes and what the person wants there.
function put(kind, letter) {
  const q = frameAt(), dur = Math.round(fps() * 3), freeOn = f => !f.lock && !onTrack(f.id).some(c => c.start < q + dur && endOf(c) > q);
  const fs = seq().tracks.filter(f => f.id[0] === letter && f.id !== letter + 1), f = (letter === "V" ? fs.slice().reverse() : fs).find(freeOn);
  if (!f) return notify(tr("no_track"));
  const c = { id: newId(), track: f.id, kind, start: q, dur, source: 0, speed: 1, db: 0, fadeIn: 0, fadeOut: 0, dissolve: 0, off: false, group: "", title: kind === "text" ? tr("text") : letter === "V" ? tr("insert_v") : tr("insert_a"), note: "" };
  change(() => { seq().clips.push(c); picked = new Set([c.id]); active = c.id; });
  tab("clip"); $("c-note")?.focus();
}
function addTrack(letter) {
  const n = Math.max(...seq().tracks.filter(f => f.id[0] === letter).map(f => +f.id[1])) + 1;
  if (n > 8) return notify(tr("many_tracks"));
  change(() => { const f = { id: letter + n, mute: false, solo: false, lock: false, hidden: false }; letter === "V" ? seq().tracks.unshift(f) : seq().tracks.push(f); });
}
// Changes the speed of these clips and moves the rest of the cut along.
function setSpeed(cs, v) {
  const N = sourceFrames(), ms = cs.filter(c => c.kind === "media"); if (!ms.length) return;
  change(() => {
    const old = ms.map(c => {
      const len = c.dur, exact = v && c.speed ? len * c.speed / v : len;  // a frozen clip has no speed: it keeps its length
      const most = v ? Math.max(1, Math.floor((N - c.source) / v + 1e-6)) : Infinity, dur = Math.min(Math.max(1, Math.round(exact)), most);
      c.speed = v;
      return { c, a: c.start, b: endOf(c), most, dur, k: Math.abs(dur - exact) <= 1 ? exact / len : dur / len };
    }).sort((x, y) => x.a - y.a);
    const go = stretch(old);
    // Pieces of the same stretch end on the same edges, so no track is one frame short of the other.
    for (const x of old) { const d = go(x.b) - go(x.a); x.dur = d > 0 && Math.abs(d - x.dur) <= 1 ? Math.min(d, x.most) : x.dur; trimTail(x.c, x.dur); }
    moveAlong(old, go);
  });
}
// Where each moment of the old cut goes: time stretches or shrinks (k) where one of these clips was playing.
function stretch(old) {
  const marks = [...new Set([0, ...old.flatMap(x => [x.a, x.b])])].sort((x, y) => x - y), at = [0], ks = [], on = new Map();
  let i = 0;
  marks.forEach((m, n) => {
    if (n) at[n] = at[n - 1] + (m - marks[n - 1]) * ks[n - 1];
    for (; i < old.length && old[i].a <= m; i++) on.set(old[i].c.track, old[i]);
    const now = [...on.values()].filter(x => x.b > m).map(x => x.k);
    ks[n] = now.length ? Math.max(...now) : 1;
  });
  return q => {
    let x = 0, y = marks.length;
    while (y - x > 1) { const z = (x + y) >> 1; if (marks[z] <= q) x = z; else y = z; }
    return Math.round(at[x] + (q - marks[x]) * ks[x] + 1e-6);
  };
}
// Something that starts in the middle of a changed clip, on another track, stays where it was.
function moveAlong(old, go) {
  const changed = new Set(old.map(x => x.c)), ends = [...old].sort((x, y) => x.b - y.b), to = new Map(), inside = new Set();
  let i = 0, e = 0, far = 0, done = 0;
  for (const q of [...new Set(seq().clips.map(c => c.start))].sort((a, b) => a - b)) {
    for (; i < old.length && old[i].a < q; i++) far = Math.max(far, old[i].b);
    for (; e < ends.length && ends[e].b <= q; e++) done = Math.max(done, to.get(ends[e].a) + ends[e].dur);
    if (far > q) inside.add(q);
    to.set(q, Math.max(go(q), done));
  }
  for (const f of seq().tracks) {
    if (f.lock) continue;
    let last = 0;
    for (const c of onTrack(f.id)) { c.start = Math.max(!changed.has(c) && inside.has(c.start) ? c.start : to.get(c.start), last); last = endOf(c); }
  }
}
const cutPoints = () => [...new Set([0, ...seq().clips.flatMap(c => [c.start, endOf(c)])])].sort((a, b) => a - b);
function goToCut(step) { const q = frameAt(), ps = cutPoints(), p = step > 0 ? ps.find(x => x > q) : ps.findLast(x => x < q); if (p !== undefined) { pause(); goToFrame(p); } }
function clearIO() { io = { a: null, b: null }; }
function setIO(k) {
  const q = frameAt() + (k === "b" ? 1 : 0);
  io[k] = q; if (io.a !== null && io.b !== null && io.b <= io.a) io[k === "a" ? "b" : "a"] = null;
  notify(k === "a" ? tr("in_set") : tr("out_set")); drawTimeline();
}
function restore() {
  const b = tl.blocks, N = sourceFrames(), F = fps(), cs = [];
  b.forEach((x, i) => { const a = Math.min(N - 1, Math.round(x.start * F)), z = i + 1 === b.length ? N : Math.min(N, Math.round(b[i + 1].start * F)); if (z > a) for (const f of ["V1", "A1"]) cs.push({ id: `b${i}${f[0].toLowerCase()}`, track: f, kind: "media", start: a, dur: z - a, source: a, speed: 1, db: 0, fadeIn: 0, fadeOut: 0, dissolve: 0, off: false, group: `g${i}`, title: x.title, note: "" }); });
  change(() => { seq().clips = cs; seq().tracks.forEach(f => f.mute = f.solo = f.lock = f.hidden = false); }, tr("restored"));
}

// ---- Player. Each version has two players taking turns: the back one waits at the next cut, so the switch shows no black.
class Pair {
  constructor(tag, place) {
    this.els = [0, 1].map(() => { const e = document.createElement(tag); e.preload = "auto"; e.preservesPitch = true; if (place) { e.disablePictureInPicture = true; place.append(e); } return e; });
    this.i = 0; this.ready = [null, null]; this.src = "";
  }
  get front() { return this.els[this.i]; }
  get rear() { return this.els[1 - this.i]; }
  load(src) { if (this.src === src) return; this.src = src; this.ready = [null, null]; this.i = 0; for (const e of this.els) { e.pause(); if (src) e.src = src; else if (e.getAttribute("src")) { e.removeAttribute("src"); e.load(); } } }
  // Leaves the back player parked at `t`. The key says which cut it is ready for.
  prepare(key, t) { const k = 1 - this.i; if (this.ready[k] === key) return; this.ready[k] = key; this.rear.pause(); this.rear.currentTime = t; }
  waiting(key) { return this.ready[1 - this.i] === key && !this.rear.seeking && this.rear.readyState >= 2; }
  flip() { this.i = 1 - this.i; this.ready[this.i] = null; }
  stop() { this.els.forEach(e => e.pause()); }
}
const pairs = [new Pair("video", $("screen")), new Pair("video", $("screen"))];  // [current version, new version]
let side = 0;  // which of the two is on screen
const picture = () => pairs[side];
Object.defineProperty(window, "video", { get: () => picture().front });
Object.defineProperty(window, "players", { get: () => pairs.map(d => d.front) });
const sounds = new Map();  // audio track -> pair of <audio>, only when the sound is not the one from the picture
let audio = null, output = null, volume = 1;
const gains = new WeakMap();
function startAudio() {
  if (!audio) { audio = new AudioContext({ latencyHint: "interactive" }); output = audio.createGain(); output.gain.value = volume; output.connect(audio.destination); }
  audio.resume().catch(() => {});
}
function setGain(e, v) {
  if (!audio) return;
  let g = gains.get(e);
  if (!g) { g = audio.createGain(); g.gain.value = 0; audio.createMediaElementSource(e).connect(g).connect(output); gains.set(e, g); g.target = 0; }
  if (Math.abs(g.target - v) > 0.0005) { g.target = v; g.gain.setTargetAtTime(v, audio.currentTime, 0.006); }  // short ramp, no click
}
const loudness = (c, q) => {  // clip volume with its fades
  let g = 10 ** (c.db / 20), x = q - c.start;
  if (c.fadeIn) g *= clamp(x / c.fadeIn, 0, 1);
  if (c.fadeOut) g *= clamp((c.dur - x) / c.fadeOut, 0, 1);
  return g;
};
const continuous = (a, b) => a && b && a.speed && a.speed === b.speed && Math.abs(a.source - a.start * a.speed - b.source + b.start * b.speed) < 0.6;
let currentClip = null, rafId = 0, before = 0, seekTarget = null, shade = 0;

let blending = false;  // a dissolve is on screen
const layer = (d, k) => { blending = !!k; pairs.forEach(x => x.els.forEach(e => { e.classList.toggle("front", e === d.front); e.classList.toggle("behind", k && e === d.rear); e.style.opacity = 1; })); };
function black(v) { v = Math.round(v * 100) / 100; if (shade !== v) { shade = v; $("black").style.opacity = v; } }
// A short gap holds the last frame, so the screen does not flick to black and back.
function longGap(q) { const m = 0.4 * fps(), cs = seq().clips.filter(c => c.kind === "media" && c.track[0] === "V" && !c.off); const a = Math.max(0, ...cs.filter(c => endOf(c) <= q).map(endOf)), b = Math.min(Infinity, ...cs.filter(c => c.start > q).map(c => c.start)); return b - a >= m; }
// Shorter than this, a fade from or to black would look like a flash.
const calm = q => q >= 0.4 * fps() - 0.5 ? q : 0;
function paint(q) {
  const c = topmost(q);
  if (!c) { if (longGap(q)) black(1); }
  else { const x = q - c.start; const i = calm(c.fadeIn), o = calm(c.fadeOut); black(1 - Math.min(i ? clamp(x / i, 0, 1) : 1, o ? clamp((c.dur - x) / o, 0, 1) : 1)); }
  const ts = audible(seq(), "V").map(f => seq().clips.find(c => c.track === f.id && c.kind !== "media" && !c.off && q >= c.start && q < endOf(c))).filter(Boolean);
  const key = ts.map(c => c.id + c.note).join("|"), l = $("titles");
  if (l.dataset.k !== key) { l.dataset.k = key; l.replaceChildren(...ts.reverse().map(c => el("div", c.kind, c.note || (c.kind === "text" ? tr("text") : tr("insert_here"))))); }
}
// Paused: moves the player to the right frame. Dragging the playhead fast does not queue seeks.
function sync() {
  const c = topmost(frameAt()); currentClip = c; layer(picture());
  if (c) {
    const v = video, t = clamp(Math.max(0, sourceOf(c, pos, fps())), 0, Math.max(0, tl.duration - 0.5 / fps()));
    seekTarget = t;
    if (!v.seeking && Math.abs(v.currentTime - t) > 0.0005) v.currentTime = t;
  }
  paint(frameAt());
}
pairs.forEach(d => d.els.forEach(e => {
  e.addEventListener("seeked", () => { if (e === video && !playing && seekTarget !== null && Math.abs(e.currentTime - seekTarget) > 0.01) e.currentTime = seekTarget; });
  e.addEventListener("error", () => { if (e === video && e.getAttribute("src")) notify(tr("e_open")); });
}));
function seek(t) {
  if (!tl) return;
  pos = clamp(t, 0, Math.max(0, (total() - 0.5) / fps()));
  if (playing) { currentClip = null; pairs[side].ready = [null, null]; sounds.forEach(d => d.stop()); }
  else sync();
  mark();
}
const goToFrame = q => seek((q + 0.5) / fps());  // middle of the frame, to stay out of its neighbor
function resync() { if (playing) { currentClip = null; picture().ready = [null, null]; } else seek(pos); }

function nextChange(q, limit) {
  for (const e of cutPoints()) if (e > q && e <= limit) { const n = topmost(e); if (n !== null && !continuous(topmost(e - 1), n)) return { e, c: n }; }
  return null;
}
function play() {
  if (playing || !tl) return;
  if (!seq().clips.length) return notify(tr("empty_cut"));
  const q = frameAt();
  if (q >= total() - 1) pos = looping && io.a !== null ? io.a / fps() : 0;
  startAudio(); playing = true; before = performance.now(); currentClip = null; playButton(); rafId = requestAnimationFrame(tick);
}
function pause() {
  if (!playing) return;
  playing = false; cancelAnimationFrame(rafId); pairs.forEach(d => d.stop()); sounds.forEach(d => d.stop());
  rate = 1; pos = clamp((frameAt() + 0.5) / fps(), 0, Math.max(0, (total() - 0.5) / fps())); playButton(); sync(); mark();
}
const playButton = () => { $("playpause").textContent = playing ? "❚❚" : "▶"; $("playpause").setAttribute("aria-label", playing ? tr("pause") : tr("play")); };
function tick(now) {
  if (!playing) return;
  rafId = requestAnimationFrame(tick);
  const F = fps(), dt = Math.min(0.1, (now - before) / 1000); before = now;
  const d = picture(), v = d.front;
  let t = pos, blocked = false;
  const c = currentClip;
  if (c && c.speed && c === topmost(frameAt())) {
    // The video itself is the clock. If it waited for the disk, the playhead waits too.
    if (v.seeking || v.readyState < 3) blocked = true;
    else { if (v.paused && !v.ended) v.play().catch(playFailed); const x = (v.currentTime * F - c.source) / c.speed / F + c.start / F; t = Math.abs(x - pos) < 0.5 ? Math.max(pos, x) : pos + dt * rate; if (v.ended) t = endOf(c) / F; }
  } else t = pos + dt * rate;
  if (blocked) { sounds.forEach(x => x.stop()); return mark(); }
  // Switches one tick before the cut, so the first frame of the next source range never shows.
  const q0 = frameAt(), near = nextChange(q0, Math.ceil((t + 0.018 * rate) * F));
  if (near && t < near.e / F) t = near.e / F;
  const end = looping && io.b !== null && io.a !== null ? io.b : total();
  if (t * F >= end - 0.01) {
    if (looping) { pos = (io.a !== null && io.b !== null ? io.a : 0) / F; currentClip = null; return; }
    pos = (total() - 0.5) / F; return pause();
  }
  pos = Math.max(t, 0);
  const q = frameAt(), nowClip = topmost(q);
  if (nowClip !== currentClip) {
    if (!nowClip) { d.stop(); currentClip = null; }
    else if (continuous(currentClip, nowClip)) currentClip = nowClip;
    else {
      const s = sourceOf(nowClip, pos, F), key = `${nowClip.id}:${nowClip.start}:${nowClip.source}`;
      if (!v.seeking && v.readyState >= 2 && Math.abs(v.currentTime - s) < 0.6 / F) { currentClip = nowClip; layer(d); }  // already in place
      else if (d.waiting(key) || d.waiting("now" + key)) {
        const old = v, blend = nowClip.dissolve && currentClip && !old.ended;  // after a gap there is nothing to dissolve from
        d.flip(); currentClip = nowClip; layer(d, blend);
        if (!blend) old.pause();
      } else { d.ready[1 - d.i]?.startsWith("now") && d.ready[1 - d.i] === "now" + key || (d.ready[1 - d.i] = null, d.prepare("now" + key, s)); d.front.pause(); pos = q0 / F > pos ? pos : pos; before = now; sounds.forEach(x => x.stop()); return mark(); }
    }
  }
  const w = d.front, k = currentClip;
  if (k) {
    const r = clamp(k.speed * rate || 1, 0.0625, 16); if (w.playbackRate !== r) w.playbackRate = r;
    if (k.speed) { if (w.paused && !w.ended) w.play().catch(playFailed); } else if (!w.paused) w.pause();
    if (blending) { const a = clamp((q - k.start) / k.dissolve, 0, 1); w.style.opacity = a; if (a >= 1 && !d.rear.paused) { d.rear.pause(); layer(d); } }
    else if (w.style.opacity !== "1") w.style.opacity = 1;
  }
  if (!k?.dissolve || q - k.start >= k.dissolve) { const p = nextChange(q, q + Math.ceil(2 * F * rate)); if (p) d.prepare(`${p.c.id}:${p.c.start}:${p.c.source}`, sourceOf(p.c, p.e / F, F)); }
  mix(q, d); paint(q); mark();
}
const playFailed = e => { if (e.name !== "AbortError") { pause(); notify(tr("e_play", e.message)); } };
// Sound that matches the picture (the usual case) comes from the video itself, always in sync. The rest plays in <audio>.
function mix(q, d) {
  const F = fps(); let owner = null;
  for (const f of audible(seq(), "A")) {
    const c = seq().clips.find(c => c.track === f.id && c.kind === "media" && !c.off && c.speed && q >= c.start && q < endOf(c));
    const t = sounds.get(f.id);
    if (c && !owner && currentClip && continuous(currentClip, c)) { owner = c; t?.stop(); if (t) t.els.forEach(e => setGain(e, 0)); upcoming(f, q, F); continue; }
    if (!c) { t?.stop(); upcoming(f, q, F); continue; }
    const x = pairFor(f.id), s = sourceOf(c, pos, F), key = `${c.id}:${c.start}:${c.source}`, r = c.speed * rate;
    if (x.clip !== c && !continuous(x.clip, c)) { if (x.waiting(key)) { x.front.pause(); setGain(x.front, 0); x.flip(); } else if (Math.abs(x.front.currentTime - s) > 0.05) x.front.currentTime = s; }
    x.clip = c;
    const e = x.front, error = s - e.currentTime;
    if (!e.seeking) { if (Math.abs(error) > 0.18) e.currentTime = s; e.playbackRate = clamp(r * (Math.abs(error) > 0.02 ? 1 + clamp(error, -.04, .04) : 1), 0.0625, 16); if (e.paused && !e.ended) e.play().catch(() => {}); }
    setGain(e, loudness(c, q)); upcoming(f, q, F);
  }
  for (const [id, t] of sounds) if (!audible(seq(), "A").some(f => f.id === id)) t.stop();
  d.els.forEach(e => setGain(e, e === d.front && owner ? loudness(owner, q) : 0));
}
function pairFor(id) { let t = sounds.get(id); if (!t) { t = new Pair("audio"); sounds.set(id, t); } t.load(mediaUrl(tl.id, tl.version)); return t; }
function upcoming(f, q, F) {
  const c = onTrack(f.id).find(c => c.kind === "media" && !c.off && c.speed && c.start > q && c.start <= q + 2 * F); if (!c) return;
  const im = topmost(c.start); if (im && continuous(im, c)) return;  // it will come from the video itself
  const x = pairFor(f.id); if (!continuous(x.clip, c)) x.prepare(`${c.id}:${c.start}:${c.source}`, sourceOf(c, c.start / F, F));
}

// ---- Timeline drawing.
let strip = null, peaks = null, stripTicket = 0;
async function loadStrip() {
  const mine = ++stripTicket, v = tl; strip = v.stripImage || null; peaks = v.peaks || null;
  const take = async name => { for (;;) { const r = await fetch(`/strip/${v.id}/${v.version}/${name}`, { headers: { "X-Grin-Key": KEY } }).catch(() => null); if (mine !== stripTicket || !r || r.status >= 400) return null; if (r.status === 200) return r; await new Promise(ok => setTimeout(ok, 1500)); } };
  if (!strip) take("strip.jpg").then(async r => { if (!r) return; const i = await createImageBitmap(await r.blob()).catch(() => null); if (i) { v.stripImage = i; if (v === tl) { strip = i; drawTimeline(); } } });
  if (!peaks) take("peaks.bin").then(async r => { if (!r) return; v.peaks = new Uint8Array(await r.arrayBuffer()); if (v === tl) { peaks = v.peaks; drawTimeline(); } });
}
const px = q => q / fps() * pps;
const heightOf = id => id === "V1" || id === "A1" ? 66 : 36;
function totalWidth() { return Math.max($("scroller").clientWidth - GUTTER, px(total()) + Math.max(240, $("scroller").clientWidth / 3)); }
let drawPending = 0;
const drawTimeline = () => { drawPending ||= requestAnimationFrame(() => { drawPending = 0; paintTimeline(); }); };
function paintTimeline() {
  if (!tl) return;
  const L = totalWidth();
  $("board").style.width = `${GUTTER + L}px`;
  const ids = seq().tracks.map(f => f.id).join();
  if ($("tracks").dataset.ids !== ids) { $("tracks").dataset.ids = ids; $("tracks").replaceChildren(...seq().tracks.map(trackRow)); }
  for (const f of seq().tracks) {
    const l = document.querySelector(`.track[data-f="${f.id}"]`);
    for (const b of l.querySelectorAll(".head button")) b.setAttribute("aria-pressed", f[b.dataset.k]);
    l.classList.toggle("locked", f.lock); l.classList.toggle("dimmed", f.hidden || f.mute);
    l.querySelector(".lane").replaceChildren(...onTrack(f.id).map(block));
  }
  markPicked(); fill(); ruler(); drawIO(); mark();
}
const ICON = { lock: "M5 9V6a3 3 0 0 1 6 0v3M3 9h10v6H3z", hidden: "M1 8q7-8 14 0q-7 8-14 0M6 8a2 2 0 1 0 4 0a2 2 0 1 0-4 0" };
function trackRow(f) {
  const l = el("div", `track ${f.id[0] === "V" ? "picture" : "sound"}`); l.dataset.f = f.id; l.style.height = `${heightOf(f.id)}px`;
  const c = el("div", "head"), bs = f.id[0] === "V" ? [["lock", "", tr("lock")], ["hidden", "", tr("hide")]] : [["lock", "", tr("lock")], ["mute", "M", tr("mute")], ["solo", "S", tr("solo")]];
  c.append(el("b", "", f.id));
  for (const [k, t, hint] of bs) {
    const b = el("button", "", t); b.dataset.k = k; b.title = hint; b.setAttribute("aria-label", `${hint} ${f.id}`);
    if (ICON[k]) b.innerHTML = `<svg viewBox="0 0 16 16"><path d="${ICON[k]}"/></svg>`;
    b.onclick = () => change(() => { const x = track(f.id); x[k] = !x[k]; });
    c.append(b);
  }
  l.append(c, el("div", "lane"));
  return l;
}
function block(c) {
  const b = el("div", `clip ${c.kind}${c.off ? " turnedoff" : ""}`); b.dataset.id = c.id;
  b.style.left = `${px(c.start)}px`; b.style.width = `${Math.max(2, px(c.dur))}px`;
  const name = (c.kind === "media" ? c.title : c.note || c.title) + (c.speed === 0 ? ` [${tr("frozen")}]` : c.speed !== 1 && c.kind === "media" ? ` [${Math.round(c.speed * 1000) / 10}%]` : "") + (c.db ? ` ${c.db > 0 ? "+" : ""}${c.db} dB` : "");
  b.append(el("canvas"), el("span", "name", name));
  for (const [k, cls] of [["fadeIn", "ramp in"], ["fadeOut", "ramp out"], ["dissolve", "blendmark"]]) if (c[k]) { const r = el("i", cls); r.style.width = `${px(c[k])}px`; b.append(r); }
  if (px(c.dur) > 16) b.append(el("i", "edge left"), el("i", "edge right"));
  b.title = `${name}\n${tcq(c.start)} – ${tcq(endOf(c))}`;
  return b;
}
const markPicked = () => document.querySelectorAll(".clip").forEach(e => e.classList.toggle("chosen", picked.has(e.dataset.id)));
// Thumbnails and waveforms only for the visible part.
function fill() {
  const r = $("scroller"), a = r.scrollLeft, z = a + r.clientWidth - GUTTER, F = fps(), byId = new Map(seq().clips.map(c => [c.id, c])), dpr = devicePixelRatio || 1;
  for (const e of document.querySelectorAll(".clip.media")) {
    const c = byId.get(e.dataset.id), k = e.firstChild; if (!c) continue;
    const x0 = Math.max(0, a - px(c.start)), x1 = Math.min(px(c.dur), z - px(c.start)), w = Math.floor(x1 - x0);
    if (w < 3) { k.width = 0; continue; }
    const sound = c.track[0] === "A", h = heightOf(c.track) - 2;
    k.style.left = `${x0}px`; k.style.width = `${w}px`; k.style.height = `${h}px`; k.width = w * dpr; k.height = h * dpr;
    const g = k.getContext("2d"); g.scale(dpr, dpr);
    const sourceAt = x => (c.source + (x0 + x) / pps * F * c.speed) / F;
    if (sound && peaks) {
      g.fillStyle = "#79dfa4"; const m = h / 2 + 5, clipGain = 10 ** (c.db / 20), mh = h / 2 - 7;
      for (let x = 0; x < w; x++) { const i = Math.floor(sourceAt(x) * 100), j = Math.max(i + 1, Math.ceil(sourceAt(x + 1) * 100)); let p = 0; for (let y = i; y < j; y++) p = Math.max(p, peaks[y] || 0); const y = Math.max(.5, Math.min(1, p / 255 * clipGain) * mh); g.fillRect(x, m - y, 1, y * 2); }
    } else if (!sound && strip && h > 40) {
      const tall = h - 16, lw = tall * THUMB_W / THUMB_H, step = tl.step || 1, n = Math.max(0, Math.ceil(tl.duration / step) - 1);
      for (let x = Math.floor(x0 / lw) * lw - x0; x < w; x += lw) { const i = clamp(Math.floor(sourceAt(clamp(x + lw / 2, -x0, px(c.dur) - x0 - 1)) / step), 0, n); g.drawImage(strip, i % THUMB_COLS * THUMB_W, Math.floor(i / THUMB_COLS) * THUMB_H, THUMB_W, THUMB_H, x, 16, lw + .5, tall); }
    }
  }
}
function ruler() {
  const k = $("ruler"), r = $("scroller"), w = r.clientWidth - GUTTER, dpr = devicePixelRatio || 1; if (w < 10) return;
  k.style.width = `${w}px`; k.width = w * dpr; k.height = RULER * dpr;
  const g = k.getContext("2d"), F = fps(), a = r.scrollLeft / pps; g.scale(dpr, dpr);
  const s = [1 / F, 2 / F, 5 / F, 10 / F, .5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800].find(s => s * pps >= 92) || 3600;
  g.font = '11px "Cascadia Mono",Consolas,monospace'; g.fillStyle = "#a9bbb2"; g.strokeStyle = "#364c43"; g.beginPath();
  for (let i = Math.floor(a / s) * 5; i * s / 5 * pps - r.scrollLeft < w; i++) { const x = Math.round(i * s / 5 * pps - r.scrollLeft) + .5, major = i % 5 === 0; g.moveTo(x, major ? 8 : 20); g.lineTo(x, RULER); if (major) g.fillText(tcq(i * s / 5 * F), x + 4, 14); }
  g.stroke();
}
function drawIO() {
  const i = $("io"), a = io.a ?? 0, b = io.b ?? total(); i.hidden = io.a === null && io.b === null;
  i.style.left = `${GUTTER + px(a)}px`; i.style.width = `${px(b - a)}px`;
}
function mark() {
  if (!tl) return;
  const x = pos * pps, r = $("scroller");
  $("playhead").style.transform = `translateX(${GUTTER + x}px)`;
  if (playing && !drag && (x < r.scrollLeft || x > r.scrollLeft + r.clientWidth - GUTTER - 30)) r.scrollLeft = x - 60;
  const t = tcq(frameAt()); if ($("now").textContent !== t) $("now").textContent = t;
  $("totaltime").textContent = tcq(io.a !== null && io.b !== null ? io.b - io.a : total());
  markList();
}
function zoomTo(z, center) {
  const r = $("scroller"), x = center ?? clamp(pos * pps - r.scrollLeft, 0, r.clientWidth - GUTTER), t = (r.scrollLeft + x) / pps;
  pps = clamp(z, Math.min(1, fitZoom()), Math.max(200, fps() * 24)); $("board").style.width = `${GUTTER + totalWidth()}px`; r.scrollLeft = t * pps - x; $("zoom").value = Math.log2(pps); drawTimeline();
}
const fitZoom = () => Math.max(.01, ($("scroller").clientWidth - GUTTER - 24) / Math.max(1, total() / fps()));
const fit = () => { pps = fitZoom(); $("scroller").scrollLeft = 0; $("zoom").value = Math.log2(pps); drawTimeline(); };

// ---- Mouse.
const frameFromX = e => (e.clientX - $("scroller").getBoundingClientRect().left - GUTTER + $("scroller").scrollLeft) / pps * fps();
function snapTo(q, except, extras = []) {  // snapping: returns the shift to the nearest edge, up to 9 px
  if (!snap) return { d: 0 };
  const targets = [frameAt(), 0, ...extras, ...seq().clips.filter(c => !except.has(c.id)).flatMap(c => [c.start, endOf(c)])]; if (io.a !== null) targets.push(io.a); if (io.b !== null) targets.push(io.b);
  let m = { d: 0, p: 9 };
  for (const x of q) for (const a of targets) { const p = Math.abs(px(a - x)); if (p < m.p) m = { d: a - x, p, em: a }; }
  return m;
}
function hint(e, txt) { const d = $("hint"); d.hidden = !txt; if (txt) { d.textContent = txt; d.style.left = `${Math.min(innerWidth - 230, e.clientX + 14)}px`; d.style.top = `${e.clientY - 34}px`; } }
function guideLine(q) { $("guide").hidden = q == null; if (q != null) $("guide").style.left = `${GUTTER + px(q)}px`; }
const edgeOf = (e, target) => { const r = target.getBoundingClientRect(), m = Math.min(9, r.width / 4); return e.clientX < r.left + m ? "i" : e.clientX > r.right - m ? "o" : null; };
const signed = q => (q < 0 ? "−" : "+") + tcq(Math.abs(q)).replace(/^00:/, "");

$("scroller").addEventListener("pointerdown", e => {
  if (!tl || e.button || drag || e.target.closest(".head,#pins button")) return;
  const q = frameFromX(e); if (e.clientX - $("scroller").getBoundingClientRect().left < GUTTER || e.offsetY > $("scroller").clientHeight && e.target === $("scroller")) return;
  document.activeElement?.blur?.(); $("menu").hidden = true;
  if (e.target.closest("#topmost")) { pause(); drag = { kind: "playhead" }; $("scroller").setPointerCapture(e.pointerId); return goToFrame(Math.max(0, Math.floor(snapHead(q, e)))); }
  const node = e.target.closest(".clip"), c = node && seq().clips.find(c => c.id === node.dataset.id), lane = e.target.closest(".track");
  if (!c) {
    if (!lane) return;
    const cs = onTrack(lane.dataset.f), b = cs.find(x => x.start > q), a = cs.filter(x => endOf(x) <= q).at(-1);
    if (!e.shiftKey) pick([]);
    if (b) { gap = { track: lane.dataset.f, a: a ? endOf(a) : 0, b: b.start }; notify(tr("gap_picked")); }
    drag = { kind: "lasso", x: e.clientX, y: e.clientY, plus: new Set(picked) }; return $("scroller").setPointerCapture(e.pointerId);
  }
  if (track(c.track).lock) return notify(tr("locked_n", c.track));
  if (tool === "c") return change(() => { const x = Math.round(q + (snap ? snapTo([q], new Set([c.id])).d : 0)), g = new Map(); (e.shiftKey ? underHead(x) : e.altKey ? [c] : linkedTo(c)).forEach(k => split(k, x, g)); });
  const together = e.altKey && tool !== "v" ? [c] : linkedTo(c);
  if (tool === "a") { pick(seq().clips.filter(x => unlocked(x) && (e.shiftKey ? x.track === c.track : true) && x.start >= c.start).map(x => x.id), c.id); }
  else if (e.shiftKey && picked.has(c.id)) { together.forEach(x => picked.delete(x.id)); return pick(picked); }
  else if (e.shiftKey) pick([...picked, ...together.map(x => x.id)], c.id);
  else if (!picked.has(c.id)) pick(together.map(x => x.id), c.id); else { active = c.id; controls(); }
  const edge = "vbnr".includes(tool) && edgeOf(e, node);
  drag = { kind: edge ? "edge" : tool === "y" ? "slip" : "move", x: e.clientX, y: e.clientY, sl: $("scroller").scrollLeft, edge, c: c.id, only: e.altKey && edge, before: snapshot(seq()), base: clone(seq()), ids: new Set(picked) };
  if (playing) pause();
  $("scroller").setPointerCapture(e.pointerId);
});
const snapHead = (q, e) => e.shiftKey ? q + snapTo([q], new Set()).d : q;

function dragTo(e) {
  const g = drag, d0 = Math.round((e.clientX - g.x + $("scroller").scrollLeft - g.sl) / pps * fps());
  if (!g.moved && Math.abs(e.clientX - g.x) < 4 && Math.abs(e.clientY - g.y) < 6) return;
  g.moved = true; Object.assign(tl.cut, clone(g.base), { rev: tl.cut.rev });  // always redo from the start of the drag
  const c = seq().clips.find(x => x.id === g.c);
  if (g.kind === "edge") {
    const cs = g.only ? [c] : linkedTo(c), edgeAt = g.edge === "i" ? c.start : endOf(c), m = snapTo([edgeAt + d0], new Set(cs.map(x => x.id)));
    const mode = tool === "v" && e.ctrlKey ? "b" : tool, d = trimEdge(cs, g.edge, d0 + m.d, mode), n = seq().clips.find(x => x.id === g.c);
    guideLine(m.d !== undefined && m.em != null && d === d0 + m.d ? m.em : null);
    hint(e, `${signed(d)}  ${tr("length")} ${tcq(n.dur)}${mode === "r" ? `  ${Math.round(n.speed * 100)}%` : ""}`);
    previewFrame(g.edge === "i" ? n.start : endOf(n) - 1);
  } else if (g.kind === "slip") {
    const cs = linkedTo(c).filter(x => x.kind === "media" && x.speed); let d = -d0;
    cs.forEach(x => d = clamp(d, -x.source, sourceFrames() - x.source - x.dur * x.speed)); d = Math.round(d); cs.forEach(x => x.source += d);
    hint(e, tr("content", signed(d))); previewFrame(c.start);
  } else {
    const ms = seq().clips.filter(x => g.ids.has(x.id) && unlocked(x)), a = Math.min(...ms.map(x => x.start)), b = Math.max(...ms.map(endOf));
    const dup = e.altKey, ins = e.ctrlKey, m = snapTo([a + d0, b + d0], dup ? new Set() : g.ids), d = Math.max(-a, d0 + m.d);
    // Up and down: only clips of the same kind as the one being dragged (picture with picture, sound with sound).
    const target = document.elementsFromPoint(e.clientX, e.clientY).find(x => x.classList?.contains("track")), letter = c.track[0];
    const ord = seq().tracks.filter(f => f.id[0] === letter).map(f => f.id), update = ms.filter(x => x.track[0] === letter);
    let dv = target && target.dataset.f[0] === letter ? ord.indexOf(target.dataset.f) - ord.indexOf(c.track) : 0;
    if (update.some(x => { const f = ord[ord.indexOf(x.track) + dv]; return !f || track(f).lock; })) dv = 0;
    move(ms, d, x => x.track[0] === letter ? ord[ord.indexOf(x.track) + dv] : x.track, { dup, ins });
    guideLine(m.em != null && d === d0 + m.d ? m.em : null);
    hint(e, `${signed(d)}${dup ? `  ${tr("duplicates")}` : ""}${ins ? `  ${tr("inserts")}` : ""}`);
  }
  drawTimeline();
}
function move(ms, d, paraFaixa, { dup, ins }) {
  const groups = new Map(), a = Math.min(...ms.map(x => x.start)), b = Math.max(...ms.map(endOf));
  let gapAt = a + d, ns = ms;
  if (dup) ns = ms.map(x => ({ ...x, id: "d" + x.id.slice(0, 20), group: x.group && "d" + x.group.slice(0, 20) }));
  else seq().clips = seq().clips.filter(x => !ms.includes(x));
  if (ins) {  // take it out here, close the hole, open room there
    if (!dup) { if (gapAt > a && gapAt < b) gapAt = a; ripple(b, a - b); if (gapAt >= b) gapAt -= b - a; }
    seq().clips.filter(x => unlocked(x) && gapAt > x.start && gapAt < endOf(x)).forEach(x => split(x, gapAt, groups));
    ripple(gapAt, b - a);
  }
  ns.forEach(x => { x.track = paraFaixa(x); x.start += gapAt - a; });
  ns.forEach(x => clearRange(x.track, x.start, endOf(x), groups));
  seq().clips.push(...ns);
  if (dup) { picked = new Set(ns.map(x => x.id)); active = ns[0].id; }
}
function previewFrame(q) { const p = pos; pos = (Math.max(0, q) + .5) / fps(); sync(); pos = p; }
let lastMove = null;
$("scroller").addEventListener("pointermove", e => {
  if (!tl) return;
  if (!drag) { const node = e.target.closest?.(".clip"); if (node) node.style.cursor = tool === "c" ? "crosshair" : tool === "y" ? "ew-resize" : "vbnr".includes(tool) && edgeOf(e, node) ? "col-resize" : "default"; return; }
  lastMove = e;
  if (drag.kind === "playhead") return goToFrame(Math.max(0, Math.floor(snapHead(frameFromX(e), e))));
  if (drag.kind === "lasso") return lasso(e);
  dragTo(e);
});
// Dragging near the edge scrolls the timeline.
setInterval(() => {
  if (!drag || !lastMove || drag.kind === "lasso") return;
  const r = $("scroller").getBoundingClientRect(), x = lastMove.clientX, v = x > r.right - 24 ? 22 : x < r.left + GUTTER + 8 && $("scroller").scrollLeft > 0 ? -22 : 0;
  if (!v || !drag.moved && drag.kind !== "playhead") return;
  $("scroller").scrollLeft += v; drag.kind === "playhead" ? goToFrame(Math.max(0, Math.floor(frameFromX(lastMove)))) : dragTo(lastMove);
}, 50);
function lasso(e) {
  const g = drag, l = $("lasso"), x0 = Math.min(g.x, e.clientX), x1 = Math.max(g.x, e.clientX), y0 = Math.min(g.y, e.clientY), y1 = Math.max(g.y, e.clientY);
  if (x1 - x0 < 4 && y1 - y0 < 4) return;
  l.hidden = false; Object.assign(l.style, { left: `${x0}px`, top: `${y0}px`, width: `${x1 - x0}px`, height: `${y1 - y0}px` });
  const ids = new Set(g.plus);
  for (const n of document.querySelectorAll(".clip")) { const r = n.getBoundingClientRect(); if (r.right > x0 && r.left < x1 && r.bottom > y0 && r.top < y1) { const c = seq().clips.find(c => c.id === n.dataset.id); if (c && unlocked(c)) linkedTo(c).forEach(s => ids.add(s.id)); } }
  pick(ids);
}
function endDrag(cancelled) {
  const g = drag; if (!g) return;
  drag = null; lastMove = null; $("lasso").hidden = true; hint(); guideLine();
  if (!g.moved) return;
  if (cancelled) { [seq().tracks, seq().clips] = JSON.parse(g.before); picked = g.ids; drawTimeline(); controls(); return sync(); }
  // The temporary ids of a duplicate become permanent.
  const flip = new Map(); for (const c of seq().clips) if (c.id[0] === "d" && !JSON.parse(g.before)[1].some(x => x.id === c.id)) { const n = newId(); flip.set(c.id, n); c.id = n; if (c.group) { if (!flip.has(c.group)) flip.set(c.group, newId()); c.group = flip.get(c.group); } }
  if (flip.size) { picked = new Set([...picked].map(i => flip.get(i) || i)); active = flip.get(active) || active; }
  record(g.before);
}
$("scroller").addEventListener("pointerup", () => endDrag(false));
$("scroller").addEventListener("pointercancel", () => endDrag(true));
$("scroller").addEventListener("lostpointercapture", () => endDrag(false));
$("scroller").addEventListener("scroll", () => { requestAnimationFrame(() => { if (tl) { fill(); ruler(); } }); });
$("scroller").addEventListener("wheel", e => {
  if (e.altKey || e.ctrlKey) { e.preventDefault(); zoomTo(pps * 2 ** (-Math.sign(e.deltaY) * .35), e.clientX - $("scroller").getBoundingClientRect().left - GUTTER); }
  else if (!e.shiftKey && $("scroller").scrollHeight <= $("scroller").clientHeight + 1 && e.deltaY) { e.preventDefault(); $("scroller").scrollLeft += e.deltaY; }
}, { passive: false });
$("scroller").addEventListener("dblclick", e => { if (e.target.closest(".clip")) { tab("clip"); $("c-note")?.focus(); } });
$("scroller").addEventListener("contextmenu", e => {
  e.preventDefault(); if (!tl || drag) return;
  const node = e.target.closest(".clip"), c = node && seq().clips.find(c => c.id === node.dataset.id), t = e.target.closest(".track"), items = [];
  if (c) {
    if (!unlocked(c)) return notify(tr("locked_n", c.track));
    if (!picked.has(c.id)) pick(linkedTo(c).map(x => x.id), c.id);
    items.push([tr("m_cut"), "Ctrl+K", () => cutHere()], [tr("m_copy"), "Ctrl+C", copy], [tr("remove"), "Delete", () => deletePicked(false)], [tr("m_ripple"), "Shift+Delete", () => deletePicked(true)],
      [c.group ? tr("m_unlink") : tr("m_link"), "", linkPicked], [c.off ? tr("m_on") : tr("m_off"), "Shift+E", toggleOff], [tr("m_props"), "", () => tab("clip")]);
  } else if (t) {
    const q = frameFromX(e), cs = onTrack(t.dataset.f), b = cs.find(x => x.start > q), a = cs.filter(x => endOf(x) <= q).at(-1);
    if (b) items.push([tr("m_gap"), "", () => closeGap({ a: a ? endOf(a) : 0, b: b.start })]);
    items.push([tr("m_paste"), "Ctrl+V", () => paste()]);
  }
  if (!items.length) return;
  $("menu").replaceChildren(...items.map(([n, k, f]) => { const b = el("button", "", n); b.append(el("kbd", "", k)); b.onclick = () => { $("menu").hidden = true; f(); }; return b; }));
  $("menu").hidden = false; const r = $("menu").getBoundingClientRect(); $("menu").style.left = `${Math.min(e.clientX, innerWidth - r.width - 6)}px`; $("menu").style.top = `${Math.min(e.clientY, innerHeight - r.height - 6)}px`;
});
addEventListener("pointerdown", e => { if (!e.target.closest("#menu")) $("menu").hidden = true; }, true);
addEventListener("resize", () => drawTimeline());

// ---- Controls of the selected clip.
function tab(which) {
  for (const a of ["clip", "notes"]) { $("tab-" + a).setAttribute("aria-pressed", a === which); $("p-" + a).hidden = a !== which; }
}
function controls() {
  const p = $("p-clip"), c = tl && seq().clips.find(c => c.id === active), F = tl ? fps() : 24;
  if (p.contains(document.activeElement) && document.activeElement.matches("input,textarea") && p.dataset.id === c?.id) return;
  p.dataset.id = c?.id ?? "";
  if (!c) return p.replaceChildren(el("p", "empty", tr("p_empty")));
  const s = sel(), v = s.find(x => x.track[0] === "V"), a = s.find(x => x.track[0] === "A"), media = c.kind === "media";
  const field = (id, name, value, un, min, max, step, apply) => {
    const l = el("label", "field", name), i = el("input"); i.type = "number"; i.id = id; i.min = min; i.max = max; i.step = step; i.value = value;
    i.onchange = () => { const x = Number(i.value); if (i.value === "" || !Number.isFinite(x)) return i.value = value; apply(clamp(x, min, max)); };
    i.onkeydown = e => { if (e.key === "Enter") i.blur(); };
    const u = el("span", "", un); l.append(i, u); return l;
  };
  const seg = q => Math.round(q / F * 100) / 100, toFrames = (x, k) => Math.min(k.dur, Math.round(x * F)), toBlack = (x, k) => x ? calm(toFrames(Math.max(x, 0.4), k)) : 0;
  const it = [el("h2", "", s.length > 2 ? tr("n_clips", s.length) : media ? c.title : c.kind === "text" ? tr("on_screen") : c.title), el("p", "times", `${c.track}  ${tcq(c.start)} – ${tcq(endOf(c))}  ${tr("length")} ${tcq(c.dur)}`)];
  if (media) {
    it.push(field("c-speed", tr("p_speed"), Math.round((c.speed || 1) * 1000) / 10, "%", 10, 1000, 5, x => setSpeed(sel(), x / 100)));
    const b = el("button", "", tr("p_freeze")); b.id = "c-freeze"; b.setAttribute("aria-pressed", c.speed === 0); b.onclick = () => setSpeed(sel(), c.speed === 0 ? 1 : 0); it.push(b);
    if (a) it.push(field("c-db", tr("p_volume"), a.db, "dB", -60, 15, 1, x => change(() => sel().forEach(k => { if (k.track[0] === "A") k.db = x; }))), field("c-ai", tr("p_ain"), seg(a.fadeIn), "s", 0, 30, .1, x => change(() => sel().forEach(k => { if (k.track[0] === "A") k.fadeIn = toFrames(x, k); }))), field("c-ao", tr("p_aout"), seg(a.fadeOut), "s", 0, 30, .1, x => change(() => sel().forEach(k => { if (k.track[0] === "A") k.fadeOut = toFrames(x, k); }))));
    if (v) it.push(field("c-dissolve", tr("p_dissolve"), seg(v.dissolve), "s", 0, 10, .1, x => change(() => sel().forEach(k => { if (k.track[0] === "V") k.dissolve = toFrames(x, k); }))), field("c-vi", tr("p_vin"), seg(v.fadeIn), "s", 0, 10, .1, x => change(() => sel().forEach(k => { if (k.track[0] === "V") k.fadeIn = toBlack(x, k); }))), field("c-vo", tr("p_vout"), seg(v.fadeOut), "s", 0, 10, .1, x => change(() => sel().forEach(k => { if (k.track[0] === "V") k.fadeOut = toBlack(x, k); }))));
  }
  const l = el("label", "field note", media ? tr("p_note") : c.kind === "text" ? tr("p_text") : tr("p_slot")), n = el("textarea"); n.id = "c-note"; n.rows = 3; n.maxLength = 1000; n.value = c.note;
  const id = c.id; n.onchange = () => change(() => { const x = seq().clips.find(x => x.id === id); if (x) x.note = n.value.trim(); }); n.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey || e.key === "Escape") { e.preventDefault(); n.blur(); } };
  l.append(n); it.push(l); p.replaceChildren(...it);
}
function dissolveHere() { const s = sel().filter(c => c.track[0] === "V" && c.kind === "media"); if (!s.length) return notify(tr("pick_dissolve")); change(() => s.forEach(c => c.dissolve = c.dissolve ? 0 : Math.min(c.dur, Math.round(fps()))), s[0].dissolve ? tr("dissolve_off") : tr("dissolve_on")); }

// ---- Tools and buttons.
function take(f) { tool = f; document.querySelectorAll("#tools [data-t]").forEach(b => b.setAttribute("aria-pressed", b.dataset.t === f)); $("scroller").dataset.t = f; }
document.querySelectorAll("#tools [data-t]").forEach(b => { b.title = `${T[b.dataset.t]} (${b.dataset.t.toUpperCase()})`; b.setAttribute("aria-label", T[b.dataset.t]); b.onclick = () => take(b.dataset.t); });
const bind = (id, f) => $(id).onclick = () => tl && f();
const toggleSnap = () => { snap = !snap; $("snap").setAttribute("aria-pressed", snap); notify(snap ? tr("snap_on") : tr("snap_off")); };
const toggleLink = () => { link = !link; $("link").setAttribute("aria-pressed", link); notify(link ? tr("link_on") : tr("link_off")); };
const toggleLoop = () => { looping = !looping; $("looping").setAttribute("aria-pressed", looping); };
bind("playpause", () => playing ? pause() : play()); bind("jump-before", () => goToCut(-1)); bind("jump-later", () => goToCut(1));
bind("q-before", () => { pause(); goToFrame(Math.max(0, frameAt() - 1)); }); bind("q-later", () => { pause(); goToFrame(frameAt() + 1); });
bind("inpoint", () => setIO("a")); bind("output", () => setIO("b")); bind("looping", toggleLoop);
bind("snap", toggleSnap); bind("link", toggleLink); bind("back", () => revert(false)); bind("redo", () => revert(true)); bind("original", restore);
bind("add-text", () => put("text", "V")); bind("insert-v", () => put("slot", "V")); bind("insert-a", () => put("slot", "A")); bind("more-v", () => addTrack("V")); bind("more-a", () => addTrack("A")); bind("fit", fit);
bind("fullscreen", () => document.fullscreenElement ? document.exitFullscreen() : $("screen").requestFullscreen().catch(() => {}));
$("zoom").oninput = e => tl && zoomTo(2 ** e.target.value);
$("sound").oninput = e => { volume = +e.target.value; if (output) output.gain.setTargetAtTime(volume, audio.currentTime, .01); };
$("screen").onclick = () => tl && (playing ? pause() : play());
$("tab-clip").onclick = () => tab("clip"); $("tab-notes").onclick = () => tab("notes");
// Divider between the panels and the timeline.
$("divider").onpointerdown = e => { $("divider").setPointerCapture(e.pointerId); $("divider").onpointermove = m => { document.documentElement.style.setProperty("--dock", `${clamp(innerHeight - m.clientY, 170, innerHeight - 260)}px`); drawTimeline(); }; };
$("divider").onpointerup = $("divider").onpointercancel = () => { $("divider").onpointermove = null; localStorage.setItem("divider", document.documentElement.style.getPropertyValue("--dock")); };
if (/^\d+(\.\d+)?px$/.test(localStorage.getItem("divider") || "")) document.documentElement.style.setProperty("--dock", localStorage.getItem("divider"));

// Default Premiere keys. M is the marker: here, the comment.
const KEYS = {
  " ": () => playing ? pause() : play(), k: pause,
  l: () => { if (!playing) return play(); rate = Math.min(4, rate * 2); notify(`${rate}x`); },
  j: () => { rate = 1; seek(pos - 1); },
  ArrowLeft: e => { pause(); goToFrame(Math.max(0, frameAt() - (e.shiftKey ? 5 : 1))); }, ArrowRight: e => { pause(); goToFrame(frameAt() + (e.shiftKey ? 5 : 1)); },
  ArrowUp: () => goToCut(-1), ArrowDown: () => goToCut(1), Home: () => { pause(); goToFrame(0); }, End: () => { pause(); goToFrame(total() - 1); },
  v: () => take("v"), a: () => take("a"), b: () => take("b"), n: () => take("n"), r: () => take("r"), c: () => take("c"), y: () => take("y"),
  s: toggleSnap, i: () => setIO("a"), o: () => setIO("b"), x: () => { const c = topmost(frameAt()); if (c) { io = { a: c.start, b: endOf(c) }; drawTimeline(); } },
  q: () => trimTo(true), w: () => trimTo(false), t: () => put("text", "V"),
  Delete: e => deletePicked(e.shiftKey), Backspace: e => deletePicked(e.shiftKey), ";": () => io.a !== null && io.b !== null && change(() => takeRange(io.a, io.b, false)), "'": () => io.a !== null && io.b !== null && change(() => { takeRange(io.a, io.b, true); clearIO(); }),
  "+": () => zoomTo(pps * 1.6), "=": () => zoomTo(pps * 1.6), "-": () => zoomTo(pps / 1.6), "\\": fit,
  Escape: () => { if (drag) return endDrag(true); $("menu").hidden = true; clearIO(); pick([]); notify(); drawTimeline(); },
};
const CTRL_KEYS = { k: e => cutHere(e.shiftKey), z: e => revert(e.shiftKey), y: () => revert(true), c: copy, x: () => { copy(); if (picked.size) change(() => takeOut(picked, false)); }, v: e => paste(e.shiftKey), a: e => pick(e.shiftKey ? [] : seq().clips.filter(unlocked).map(c => c.id)) };
const REPEATABLE = /^(Arrow|[jl+=-]$)/;
function pressKey(e, k) {
  if (e.ctrlKey) { const f = CTRL_KEYS[k]; if (!f) return false; if (!e.repeat) f(e); return true; }
  if (e.shiftKey && k === "e") return toggleOff(), true;
  if (e.shiftKey && k === "d") return e.repeat || dissolveHere(), true;
  const f = KEYS[k]; if (!f || e.shiftKey && !/^(Arrow|Delete|Backspace|\+)/.test(k)) return false;
  if (!e.repeat || REPEATABLE.test(k)) f(e);
  return true;
}
take("v"); tab("notes");
// Alt+drag and Alt+wheel: releasing Alt does not move focus to the window menu, which would swallow the next key.
addEventListener("keyup", e => { if (e.key === "Alt") e.preventDefault(); });

boot().catch(e => notify(e.message));
