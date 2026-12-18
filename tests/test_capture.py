"""Screen recording page script. Mocks only: no real screen, camera, microphone or network."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from grin import i18n

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "grin" / "web" / "capture.js"
DOC = ROOT / "docs" / "CAPTURE.md"

# A tiny fake browser. Every device call is recorded, never performed.
HARNESS = r"""
'use strict'
const vm = require('vm')
const assert = require('assert')
const SOURCE = __SOURCE__
const tick = () => new Promise(r => setTimeout(r, 0))

class El {
  constructor(tag) {
    this.tagName = tag.toUpperCase(); this.children = []; this.parentNode = null; this.attrs = {}
    this.style = {}; this.dataset = {}; this.hidden = false; this.disabled = false; this.textContent = ''
    this.listeners = {}; this.videoWidth = 0; this.videoHeight = 0
  }
  append(...kids) { for (const k of kids) { k.parentNode = this; this.children.push(k) } }
  setAttribute(k, v) { this.attrs[k] = String(v) }
  getAttribute(k) { return this.attrs[k] }
  removeAttribute(k) { delete this.attrs[k]; if (k === 'href') delete this.href }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f) }
  play() { return Promise.resolve() }
}
class Track {
  constructor(kind) { this.kind = kind; this.stopped = false; this.listeners = {} }
  stop() { this.stopped = true }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f) }
  fire(t) { for (const f of this.listeners[t] || []) f({}) }
  getSettings() { return { width: 1920, height: 1080 } }
}
class Stream {
  constructor(tracks, label) { this.tracks = tracks; this.label = label || 'display' }
  getTracks() { return [...this.tracks] }
  getVideoTracks() { return this.tracks.filter(t => t.kind === 'video') }
  getAudioTracks() { return this.tracks.filter(t => t.kind === 'audio') }
  addTrack(t) { this.tracks.push(t) }
}

function load(o) {
  o = o || {}
  const env = { display: [], user: [], recorders: [], revoked: [], windowListeners: {}, docListeners: {},
    observers: [], intervals: new Map(), confirmAnswer: true, confirms: 0, draws: 0, network: 0 }
  const box = env.box = new El('div')
  env.hasBox = o.box !== false
  env.displayStream = () => new Stream([new Track('video')].concat(o.systemAudio === false ? [] : env.wantAudio ? [new Track('audio')] : []))
  const devices = {}
  if (o.display !== false) devices.getDisplayMedia = opts => {
    env.display.push(opts)
    env.wantAudio = opts.audio
    if (o.reject) return Promise.reject(Object.assign(new Error('no'), { name: o.reject }))
    env.screen = env.displayStream()
    return Promise.resolve(env.screen)
  }
  devices.getUserMedia = opts => {
    env.user.push(opts)
    if (o.noCamera) return Promise.reject(Object.assign(new Error('no'), { name: 'NotAllowedError' }))
    env.camera = new Stream([new Track('video')], 'camera')
    return Promise.resolve(env.camera)
  }
  class MediaRecorder {
    constructor(stream, options) {
      if (options && o.rejectOptions) throw new Error('bad type')
      this.stream = stream; this.options = options; this.state = 'inactive'
      this.mimeType = (options && options.mimeType) || o.defaultType || 'video/webm'
      env.recorders.push(this)
    }
    start(slice) { this.state = 'recording'; this.slice = slice }
    stop() {
      this.state = 'inactive'
      if (!o.empty) this.ondataavailable({ data: { size: 2097152 } })
      Promise.resolve().then(() => this.onstop && this.onstop())
    }
    static isTypeSupported(t) { return (o.types || ['video/webm;codecs=vp9,opus', 'video/webm']).includes(t) }
  }
  const documentElement = { lang: o.lang || 'en' }
  const document = {
    documentElement, readyState: o.readyState || 'complete',
    getElementById: id => id === 'capture' && env.hasBox ? box : null,
    createElement: tag => {
      const el = new El(tag)
      if (tag === 'canvas') {
        el.getContext = () => ({ drawImage: () => { env.draws++ } })
        el.captureStream = fps => { env.canvasFps = fps; return new Stream([new Track('video')], 'canvas') }
      }
      return el
    },
    addEventListener: (t, f) => { (env.docListeners[t] = env.docListeners[t] || []).push(f) }
  }
  let next = 0
  const sandbox = {
    strings: new Proxy(__WORDS__, { get: (words, key) => words[key][documentElement.lang.startsWith('pt') ? 1 : 0] }),
    console, document, Promise, Date, Math, String, Object, Error, setTimeout,
    navigator: o.noDevices ? {} : { mediaDevices: devices },
    MediaRecorder: o.noRecorder ? undefined : MediaRecorder,
    Blob: class { constructor(parts, opts) { this.size = parts.reduce((a, p) => a + p.size, 0); this.type = opts.type } },
    URL: { createObjectURL: b => { env.blob = b; return 'blob:grin/' + (++next) }, revokeObjectURL: u => env.revoked.push(u) },
    setInterval: (f, ms) => { const id = ++next; env.intervals.set(id, { f, ms }); return id },
    clearInterval: id => { env.intervals.delete(id) },
    confirm: () => { env.confirms++; return env.confirmAnswer },
    MutationObserver: class { constructor(cb) { this.cb = cb } observe(target, opts) { env.observers.push({ cb: this.cb, target, opts }) } },
    addEventListener: (t, f) => { (env.windowListeners[t] = env.windowListeners[t] || []).push(f) },
    fetch: () => { env.network++ }, XMLHttpRequest: function () { env.network++ }, WebSocket: function () { env.network++ }
  }
  sandbox.window = sandbox
  const context = vm.createContext(sandbox)
  // The same top-level names the GRIN player declares. A clash would throw here.
  vm.runInContext("const $ = id => null; const video = null; const key = ''; let text = strings, run = null, notes = [], " +
    "measured = null; let pendingStop = null, heldAt = null; function end() {} function show() {} function begin() {} " +
    "function problem() {} const clock = t => t; const fail = e => e; async function api() {}", context)
  vm.runInContext(SOURCE, context, { filename: 'capture.js' })
  Object.assign(env, { document, sandbox, context, documentElement })
  return env
}

function visible(el) { for (let e = el; e; e = e.parentNode) if (e.hidden) return false; return true }
function walk(el, out) { out.push(el); el.children.forEach(c => walk(c, out)); return out }
const all = env => walk(env.box, []).filter(visible)
const text = env => all(env).map(e => e.textContent).filter(Boolean).join(' | ')
function find(env, label) {
  const hit = all(env).find(e => /BUTTON|A/.test(e.tagName) && e.textContent.startsWith(label))
  assert.ok(hit, 'no visible control "' + label + '" in: ' + text(env))
  return hit
}
function click(env, label) {
  const el = find(env, label)
  assert.ok(!el.disabled, label + ' is disabled')
  for (const f of el.listeners.click || []) f({})
}
const checkbox = env => all(env).find(e => e.tagName === 'INPUT' && e.type === 'checkbox')
function leaving(env) {
  const e = { prevented: false, preventDefault() { this.prevented = true } }
  for (const f of env.windowListeners.beforeunload || []) f(e)
  return e.prevented
}
async function recording(o) {
  const env = load(o)
  click(env, 'Record screen')
  click(env, 'Choose what to share')
  await tick()
  return env
}
"""


@unittest.skipUnless(shutil.which("node"), "Node.js needed for the fake browser")
class CaptureBehaviour(unittest.TestCase):
    def run_js(self, body):
        code = HARNESS.replace("__SOURCE__", json.dumps(SCRIPT.read_text("utf-8")))
        code = code.replace("__WORDS__", json.dumps({k: v for k, v in i18n.WEB.items() if k.startswith("capture_")}))
        code += "\n;(async () => {\n" + body + "\n})().then(() => console.log('ok'), e => { console.error(e); process.exit(1) })\n"
        out = subprocess.run(["node", "-"], input=code.encode(), capture_output=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr.decode(errors="replace"))
        self.assertEqual(out.stdout.decode().strip().splitlines()[-1], "ok")

    def test_loads_beside_the_player_and_waits_for_a_click(self):
        self.run_js("""
            const env = load()
            find(env, 'Record screen')
            assert.ok(!/Privacy/.test(text(env)))
            assert.strictEqual(env.display.length, 0)
            assert.strictEqual(env.user.length, 0)
            assert.strictEqual(env.recorders.length, 0)
            assert.strictEqual(leaving(env), false)
            assert.ok(walk(env.box, []).every(e => !e.id && !e.attrs.id), 'ids could clash with the player')
        """)

    def test_missing_container_is_quiet_and_late_container_mounts(self):
        self.run_js("""
            const env = load({ box: false })
            assert.strictEqual(env.box.children.length, 0)
            const late = load({ box: false, readyState: 'loading' })
            assert.strictEqual(late.box.children.length, 0)
            late.hasBox = true
            late.docListeners.DOMContentLoaded.forEach(f => f())
            find(late, 'Record screen')
        """)

    def test_unsupported_browser_explains_and_offers_nothing(self):
        self.run_js("""
            for (const o of [{ display: false }, { noRecorder: true }, { noDevices: true }]) {
              const env = load(o)
              assert.match(text(env), /This browser cannot record the screen/)
              assert.ok(!all(env).some(e => e.tagName === 'BUTTON'), 'buttons shown: ' + text(env))
            }
        """)

    def test_privacy_warning_comes_before_the_browser_picker(self):
        self.run_js("""
            const env = load()
            click(env, 'Record screen')
            assert.match(text(env), /Privacy: the recording shows everything/)
            assert.match(text(env), /microphone is not recorded here/)
            assert.strictEqual(checkbox(env).checked, undefined)
            assert.strictEqual(env.display.length, 0)
            click(env, 'Choose what to share')
            assert.strictEqual(env.display.length, 1, 'picker must open in the same click')
            assert.deepStrictEqual(env.display[0].audio, false)
            assert.ok(find(env, 'Waiting for the browser').disabled)
            await tick()
            const r = env.recorders[0]
            assert.strictEqual(r.state, 'recording')
            assert.strictEqual(r.slice, 1000)
            assert.strictEqual(r.options.mimeType, 'video/webm;codecs=vp9,opus')
            assert.strictEqual(r.stream, env.screen)
            assert.match(text(env), /REC 00:00 \\(screen\\)/)
            assert.strictEqual(env.user.length, 0, 'never asks for camera or microphone')
            assert.strictEqual(leaving(env), true)
            assert.strictEqual(env.network, 0)
        """)

    def test_stop_gives_an_explicit_webm_download(self):
        self.run_js("""
            const env = await recording()
            click(env, 'Stop and save')
            await tick()
            assert.strictEqual(env.recorders[0].state, 'inactive')
            assert.ok(env.screen.getTracks().every(t => t.stopped))
            assert.ok(!/REC/.test(text(env)), 'indicator left on: ' + text(env))
            assert.strictEqual(env.intervals.size, 0, 'timers left running')
            const link = find(env, 'Save WebM (2.0 MB)')
            assert.strictEqual(link.tagName, 'A')
            assert.match(link.download, /^grin-capture-\\d{8}-\\d{6}\\.webm$/)
            assert.strictEqual(link.href, 'blob:grin/' + link.href.split('/').pop())
            assert.strictEqual(env.blob.type, 'video/webm;codecs=vp9,opus')
            assert.match(text(env), /Not saved yet/)
            assert.strictEqual(leaving(env), true, 'unsaved recording must hold the page')
            click(env, 'Save WebM')
            await tick()
            assert.strictEqual(leaving(env), false)
            assert.ok(!all(env).some(e => e.textContent === 'Discard'))
            click(env, 'Record again')
            assert.deepStrictEqual(env.revoked, [link.href || env.revoked[0]])
            assert.match(text(env), /Privacy/)
        """)

    def test_browser_stop_sharing_bar_finishes_once(self):
        self.run_js("""
            const env = await recording()
            const track = env.screen.getVideoTracks()[0]
            track.fire('ended')
            track.fire('ended')
            await tick()
            assert.strictEqual(env.recorders.length, 1)
            assert.ok(env.screen.getTracks().every(t => t.stopped))
            find(env, 'Save WebM')
            assert.ok(!/REC/.test(text(env)))
        """)

    def test_system_audio_only_when_asked(self):
        self.run_js("""
            const env = load()
            click(env, 'Record screen')
            checkbox(env).checked = true
            click(env, 'Choose what to share')
            await tick()
            assert.strictEqual(env.display[0].audio, true)
            assert.strictEqual(env.recorders[0].stream.getAudioTracks().length, 1)
            assert.match(text(env), /screen \\+ system audio/)
            const quiet = load({ systemAudio: false })
            click(quiet, 'Record screen')
            checkbox(quiet).checked = true
            click(quiet, 'Choose what to share')
            await tick()
            assert.match(text(quiet), /No system audio was shared/)
            assert.strictEqual(quiet.recorders[0].state, 'recording')
        """)

    def test_cancelled_picker_records_nothing(self):
        self.run_js("""
            for (const name of ['NotAllowedError', 'SecurityError', 'NotReadableError']) {
              const env = load({ reject: name })
              click(env, 'Record screen')
              click(env, 'Choose what to share')
              await tick()
              assert.strictEqual(env.recorders.length, 0)
              assert.match(text(env), name === 'NotAllowedError' ? /was cancelled/ : name === 'SecurityError' ? /was blocked/ : /Recording failed: NotReadableError/)
              assert.ok(!find(env, 'Choose what to share').disabled)
              assert.strictEqual(leaving(env), false)
              click(env, 'Cancel')
              find(env, 'Record screen')
            }
        """)

    def test_camera_only_after_its_own_click(self):
        self.run_js("""
            const env = load()
            click(env, 'Record screen')
            assert.strictEqual(env.user.length, 0)
            click(env, 'Turn on camera')
            await tick()
            assert.strictEqual(env.user.length, 1)
            assert.strictEqual(env.user[0].audio, false)
            assert.ok(all(env).some(e => e.tagName === 'VIDEO' && e.srcObject === env.camera), 'no camera preview')
            checkbox(env).checked = true
            click(env, 'Choose what to share')
            await tick()
            const r = env.recorders[0]
            assert.strictEqual(r.stream.label, 'canvas')
            assert.strictEqual(env.canvasFps, 30)
            assert.strictEqual(r.stream.getAudioTracks().length, 1, 'system audio joins the composite')
            assert.ok(env.draws > 0)
            assert.match(text(env), /screen \\+ system audio \\+ camera/)
            click(env, 'Turn off camera')
            assert.ok(env.camera.getTracks().every(t => t.stopped))
            assert.strictEqual(r.state, 'recording')
            click(env, 'Stop and save')
            await tick()
            assert.ok(env.screen.getTracks().every(t => t.stopped))
            assert.strictEqual(env.intervals.size, 0)

            const off = load()
            click(off, 'Record screen')
            click(off, 'Turn on camera')
            await tick()
            click(off, 'Cancel')
            assert.ok(off.camera.getTracks().every(t => t.stopped), 'cancel must release the camera')

            const blocked = load({ noCamera: true })
            click(blocked, 'Record screen')
            click(blocked, 'Turn on camera')
            await tick()
            assert.match(text(blocked), /Camera unavailable or blocked/)
            click(blocked, 'Choose what to share')
            await tick()
            assert.strictEqual(blocked.recorders[0].stream, blocked.screen)
        """)

    def test_discard_asks_before_dropping_an_unsaved_file(self):
        self.run_js("""
            const env = await recording()
            click(env, 'Stop and save')
            await tick()
            env.confirmAnswer = false
            click(env, 'Discard')
            assert.strictEqual(env.confirms, 1)
            find(env, 'Save WebM')
            assert.deepStrictEqual(env.revoked, [])
            env.confirmAnswer = true
            click(env, 'Discard')
            assert.strictEqual(env.revoked.length, 1)
            assert.strictEqual(leaving(env), false)
            find(env, 'Record screen')
        """)

    def test_language_follows_the_page(self):
        self.run_js("""
            const env = load({ lang: 'pt-BR' })
            click(env, 'Gravar tela')
            assert.match(text(env), /Privacidade: a gravacao mostra tudo/)
            find(env, 'Escolher o que compartilhar')
            env.documentElement.lang = 'en'
            assert.deepStrictEqual(Array.from(env.observers[0].opts.attributeFilter), ['lang'])
            assert.strictEqual(env.observers[0].target, env.documentElement)
            env.observers.forEach(o => o.cb())
            find(env, 'Choose what to share')
        """)

    def test_browsers_without_webm_still_save_their_own_format(self):
        self.run_js("""
            const env = await recording({ types: [], defaultType: 'video/mp4' })
            assert.strictEqual(env.recorders[0].options, undefined)
            click(env, 'Stop and save')
            await tick()
            const link = find(env, 'Save video')
            assert.match(link.download, /\\.mp4$/)
            assert.match(text(env), /cannot make WebM/)
            const retry = await recording({ rejectOptions: true })
            assert.strictEqual(retry.recorders[0].options, undefined)
            assert.strictEqual(retry.recorders[0].state, 'recording')
        """)

    def test_empty_recording_and_leaving_the_page_clean_up(self):
        self.run_js("""
            const env = await recording({ empty: true })
            click(env, 'Stop and save')
            await tick()
            assert.match(text(env), /Nothing was recorded/)
            assert.strictEqual(env.revoked.length, 0)
            find(env, 'Record screen')

            const gone = await recording()
            gone.windowListeners.pagehide.forEach(f => f({ persisted: false }))
            assert.ok(gone.screen.getTracks().every(t => t.stopped))
            assert.strictEqual(gone.intervals.size, 0)
        """)


class CaptureSource(unittest.TestCase):
    def setUp(self):
        self.source = SCRIPT.read_text("utf-8")
        self.code = re.sub(r"//[^\n]*", "", self.source)

    def test_plain_ascii(self):
        SCRIPT.read_bytes().decode("ascii")

    def test_classic_script_with_nothing_global(self):
        self.assertTrue(self.code.lstrip().startswith(";(function () {"))
        self.assertTrue(self.code.rstrip().endswith("})()"))
        self.assertNotRegex(self.code, r"^\s*(import|export)\b")

    def test_no_network(self):
        for word in ("fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "EventSource", "http://", "https://",
                     "navigator.share", "RTCPeerConnection", "importScripts", "new Worker"):
            self.assertNotIn(word, self.code)

    def test_no_auto_download_and_no_blinking(self):
        self.assertNotRegex(self.code, r"\.click\(\)")
        for word in ("animation", "blink", "transition", "requestAnimationFrame"):
            self.assertNotIn(word, self.code)
        self.assertNotIn("onbeforeunload", self.code)

    def test_camera_never_takes_the_microphone(self):
        calls = re.findall(r"getUserMedia\(([^\n]*)", self.code)
        self.assertEqual(len(calls), 1)
        self.assertIn("audio: false", calls[0])

    def test_doc_covers_privacy_and_limits(self):
        doc = DOC.read_text("utf-8")
        for words in ("capture.js", "WebM", "getDisplayMedia", "MediaRecorder", "camera", "beforeunload"):
            self.assertIn(words, doc)


if __name__ == "__main__":
    unittest.main()
