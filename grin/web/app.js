// GRIN review page. It talks only to the local server that opened it.
'use strict'
const $ = id => document.getElementById(id)
const video = $('video')
// The key arrives after # (never sent in a request line) and stays for reloads of this tab.
const key = location.hash.slice(1) || sessionStorage.getItem('grin') || ''
sessionStorage.setItem('grin', key)
history.replaceState(null, '', '/')

let text = {}, run = null, notes = [], measured = null

async function api(path, body) {
  const options = { headers: { 'X-Grin-Key': key }, cache: 'no-store' }
  if (body !== undefined) Object.assign(options, { method: 'POST', body: body instanceof Blob ? body : JSON.stringify(body) })
  const response = await fetch(path, options)
  const data = await response.json()
  if (!response.ok) throw Error(data.error || response.status)
  return data
}
function problem(message) { $('problem').textContent = message || ''; $('problem').hidden = !message }
const fail = e => problem(text.error + ': ' + e.message)
const clock = t => String(Math.floor(t / 60)).padStart(2, '0') + ':' + (t % 60).toFixed(1).padStart(4, '0')

// The real frame rate, from the times of the frames on screen. Only used when ffprobe is missing.
const gaps = []
let lastFrame = null
function measure(_, frame) {
  if (lastFrame !== null && frame.mediaTime > lastFrame.time) {
    gaps.push((frame.mediaTime - lastFrame.time) / (frame.presentedFrames - lastFrame.count))
    if (gaps.length >= 40) {
      const middle = [...gaps].sort((a, b) => a - b)[20]
      const common = [23.976, 24, 25, 29.97, 30, 50, 59.94, 60]
      measured = common.reduce((a, b) => Math.abs(b - 1 / middle) < Math.abs(a - 1 / middle) ? b : a)
      return
    }
  }
  lastFrame = { time: frame.mediaTime, count: frame.presentedFrames }
  video.requestVideoFrameCallback(measure)
}
if (video.requestVideoFrameCallback) video.requestVideoFrameCallback(measure)

// Where the video was at each moment of the recording.
function sample() {
  if (!run) return
  const still = video.paused || video.seeking || video.ended || video.readyState < 3
  run.track.push([Math.round(performance.now() - run.t0), video.currentTime, still ? 0 : video.playbackRate])
}
for (const event of ['play', 'playing', 'pause', 'seeking', 'seeked', 'ratechange', 'waiting', 'ended']) video.addEventListener(event, sample)

async function begin(withVoice) {
  if (run || $('typed').disabled) return
  $('typed').disabled = $('record').disabled = true
  clearMark()
  problem('')
  let stream = null
  if (withVoice) {
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }) }
    catch { problem(text.no_mic) }
  }
  try { await api('/start', {}) } catch (e) { stream?.getTracks().forEach(t => t.stop()); return fail(e) }
  finally { $('typed').disabled = $('record').disabled = false }
  const now = run = { t0: performance.now(), track: [], typed: [], stream, sending: Promise.resolve() }
  if (stream) {
    try {
      const audio = now.audio = new AudioContext()
      const gain = now.gain = audio.createGain()
      gain.gain.value = Number($('mic_gain').value)
      const meter = audio.createAnalyser()
      const output = audio.createMediaStreamDestination()
      audio.createMediaStreamSource(stream).connect(gain).connect(meter).connect(output)
      now.stream = output.stream
      now.source = stream
      const recorder = now.recorder = new MediaRecorder(now.stream, { mimeType: 'audio/webm;codecs=opus' })
      recorder.ondataavailable = e => {
        if (e.data.size) now.sending = now.sending.then(() => api('/audio', e.data)).catch(fail)
      }
      recorder.onstart = () => { now.t0 = performance.now(); now.track = []; sample() }
      recorder.start(4000)
      const wave = new Float32Array(meter.fftSize)
      now.meter = setInterval(() => {
        meter.getFloatTimeDomainData(wave)
        const level = Math.sqrt(wave.reduce((a, b) => a + b * b, 0) / wave.length)
        $('meter').firstElementChild.style.transform = `scaleX(${Math.min(1, level * 8)})`
      }, 250)
    } catch {
      stream.getTracks().forEach(t => t.stop())
      now.audio?.close()
      now.recorder = now.stream = stream = null
      problem(text.no_mic)
    }
  }
  $('mic_control').hidden = !stream
  $('tools').hidden = false
  liveBegin(now)
  now.sampler = setInterval(sample, 500)
  sample()
  $('mode').textContent = stream ? text.listening : text.typing
  $('meter').hidden = !stream
  $('count').textContent = ''
  $('record').hidden = $('typed').hidden = $('result').hidden = true
  $('stop').hidden = $('write').hidden = $('live').hidden = false
  video.play().catch(() => {})
}
let pendingStop = null
async function submitStop() {
  $('stop').hidden = true
  try {
    const status = await api('/stop', pendingStop)
    pendingStop = null
    show(status)
  } catch (e) {
    $('stop').hidden = false
    fail(e)
  }
}
async function end() {
  if (pendingStop) return submitStop()
  const now = run
  if (!now) return
  addNote()
  clearMark()
  liveEnd(now)
  $('mic_control').hidden = $('queue').hidden = $('tools').hidden = true
  if (document.fullscreenElement) document.exitFullscreen().catch(fail)
  sample()
  run = null
  clearInterval(now.sampler); clearInterval(now.meter)
  video.pause()
  $('stop').hidden = $('write').hidden = $('live').hidden = true
  if (now.recorder) {
    if (now.recorder.state !== 'inactive') {
      await new Promise(resolve => { now.recorder.onstop = resolve; now.recorder.stop() })
    }
    now.source.getTracks().forEach(t => t.stop())
    now.stream.getTracks().forEach(t => t.stop())
    now.audio.close()
  }
  await now.sending
  pendingStop = { track: now.track, typed: now.typed, fps: measured, width: video.videoWidth || null,
    height: video.videoHeight || null, duration: Number.isFinite(video.duration) ? video.duration : null }
  await submitStop()
}

function drawNotes() {
  $('notes').replaceChildren(...notes.map((n, i) => {
    const row = document.createElement('li')
    const time = Object.assign(document.createElement('button'), { className: 'time', textContent: clock(n.t), type: 'button' })
    if (n.end != null) time.textContent += ' - ' + clock(n.end)
    if (n.drawing) time.textContent += ' / ' + text[n.drawing.kind]
    time.onclick = () => visit(n)
    const replay = Object.assign(document.createElement('button'), {type:'button', textContent:text.play_note})
    replay.onclick = () => visit(n, true)
    const input = Object.assign(document.createElement('input'), { value: n.text, maxLength: 1000 })
    input.setAttribute('aria-label', clock(n.t))
    input.oninput = () => { n.text = input.value }
    const drop = Object.assign(document.createElement('button'), { textContent: text.remove, type: 'button' })
    drop.onclick = () => { notes.splice(i, 1); drawNotes() }
    row.append(time, input, replay, drop)
    return row
  }))
  if (!notes.length) $('notes').append(Object.assign(document.createElement('li'), { textContent: text.none }))
}
function show(s) {
  const busy = ['transcribing', 'saving'].includes(s.state), editable = s.state === 'edit' || s.state === 'saved'
  $('result').hidden = !busy && !editable
  $('record').hidden = $('typed').hidden = busy || editable
  $('speech').hidden = busy || editable
  $('wait').hidden = !busy
  $('form').hidden = !editable
  $('saved').hidden = s.state !== 'saved'
  $('notes').hidden = busy
  if (busy) {
    $('heading').textContent = text[s.state]
    $('wait').textContent = s.state === 'saving' ? '' : text.first_time
    setTimeout(() => api('/status').then(show).catch(fail), 1000)
  }
  if (editable) {
    $('heading').textContent = s.state === 'saved' ? text.saved : text.edit
    notes = s.notes
    $('fps').value ||= s.info.fps || measured || 24
    $('start').value ||= '01:00:00:00'
    $('folder').textContent = s.folder
    problem(s.error === 'no-whisper' ? text.no_whisper : s.error && text.error + ': ' + s.error)
    drawNotes()
    $('heading').focus()
  }
}

$('record').onclick = () => begin(true)
$('typed').onclick = () => begin(false)
$('stop').onclick = end
$('again').onclick = () => { clearMark(); $('speech').hidden = false; $('result').hidden = true; $('record').hidden = $('typed').hidden = false; video.currentTime = 0; scrollTo(0, 0) }
$('save').onclick = async () => {
  problem('')
  $('save').disabled = true
  try { show(await api('/save', { notes, fps: parseFloat($('fps').value.replace(',', '.')), start: $('start').value })) } catch (e) { fail(e) }
  $('save').disabled = false
}
const ink = $('ink'), ctx = ink.getContext('2d')
let tool = null, drawing = null, pointer = null, inTime = null, outTime = null, heldAt = null
let playbackEnd = null, initialPosition = 0, positionDirty = false
const feedback = msg => { $('feedback').textContent = msg }
const clamp = value => Math.max(0, Math.min(1, value))

// Coordinates are relative to the underlying frame, never the letterboxing or screen.
function fitInk() {
  if (!video.videoWidth || !video.videoHeight) return
  const scale = Math.min(video.clientWidth / video.videoWidth, video.clientHeight / video.videoHeight)
  const width = video.videoWidth * scale, height = video.videoHeight * scale
  Object.assign(ink.style, { width: width + 'px', height: height + 'px',
    left: (video.clientWidth - width) / 2 + 'px', top: (video.clientHeight - height) / 2 + 'px' })
  ink.width = Math.round(width * devicePixelRatio)
  ink.height = Math.round(height * devicePixelRatio)
  paint()
}
function paint() {
  ctx.clearRect(0, 0, ink.width, ink.height)
  if (!drawing) return
  const points = drawing.points.map(([x, y]) => [x * ink.width, y * ink.height])
  const [x, y] = points[0]
  ctx.beginPath()
  ctx.lineJoin = ctx.lineCap = 'round'
  if (drawing.kind === 'region') {
    const [a, b] = points[1]
    ctx.rect(x, y, a - x, b - y)
    ctx.fillStyle = '#ffc25630'
    ctx.fill()
  } else if (points.length === 1) {
    ctx.arc(x, y, 11 * devicePixelRatio, 0, Math.PI * 2)
  } else {
    ctx.moveTo(x, y)
    points.slice(1).forEach(p => ctx.lineTo(...p))
  }
  for (const [color, width] of [['#05120e', 6], ['#ffcf57', 3]]) {
    ctx.strokeStyle = color
    ctx.lineWidth = width * devicePixelRatio
    ctx.stroke()
  }
}
function setTool(kind) {
  tool = kind
  ink.classList.toggle('drawing', Boolean(kind))
  document.querySelectorAll('[data-tool]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.tool === kind)))
  if (kind) { video.pause(); feedback(text.draw_hint) }
}
document.querySelectorAll('[data-tool]').forEach(b => { b.onclick = () => setTool(tool === b.dataset.tool ? null : b.dataset.tool) })
function point(event) {
  const box = ink.getBoundingClientRect()
  return [clamp((event.clientX - box.left) / box.width), clamp((event.clientY - box.top) / box.height)]
}
ink.onpointerdown = event => {
  if (!run || !tool || pointer !== null || event.button !== 0) return
  video.pause()
  ink.setPointerCapture(event.pointerId)
  pointer = event.pointerId
  heldAt = video.currentTime
  const p = point(event)
  drawing = {kind: tool, points: tool === 'region' ? [p, p] : [p]}
  paint()
}
ink.onpointermove = event => {
  if (pointer !== event.pointerId || !drawing) return
  const p = point(event)
  if (tool === 'region') drawing.points[1] = p
  if (tool === 'pen' && drawing.points.length < 512) drawing.points.push(p)
  paint()
}
ink.onpointerup = event => {
  if (pointer !== event.pointerId) return
  ink.onpointermove(event)
  pointer = null
  setTool(null)
  feedback(text.pin + ' / ' + clock(heldAt))
  $('note').focus({preventScroll: true})
}
ink.onpointercancel = () => clearMark()
function clearMark() {
  drawing = heldAt = pointer = inTime = outTime = playbackEnd = null
  setTool(null)
  paint()
  feedback('')
}
$('clear').onclick = clearMark
$('in').onclick = () => {
  inTime = video.currentTime
  outTime = null
  feedback(text.in_point + ' / ' + clock(inTime))
}
$('out').onclick = () => {
  if (inTime === null || video.currentTime <= inTime) return feedback(text.bad_range)
  outTime = video.currentTime
  video.pause()
  feedback(clock(inTime) + ' - ' + clock(outTime))
  $('note').focus()
}
function visit(n, replay = false) {
  video.pause()
  clearMark()
  video.currentTime = replay ? n.t : n.drawing?.at ?? n.t
  drawing = n.drawing || null
  paint()
  feedback(text.at_frame + ' ' + clock(n.t) + ' / ' + n.text)
  if (replay) {
    playbackEnd = n.end || n.t + 3
    video.play().catch(fail)
  }
}
function renderDrafts() {
  $('count').textContent = run.typed.length
  $('queue').hidden = !run.typed.length
  $('drafts').replaceChildren(...run.typed.slice().reverse().map(n => {
    const item = document.createElement('li')
    const time = Object.assign(document.createElement('button'), {className: 'time', textContent: clock(n.t)})
    time.onclick = () => { visit(n); drawing = null } // Preview only; do not attach it to a new note.
    item.append(time, Object.assign(document.createElement('span'), {textContent:n.text}))
    return item
  }))
}
function addNote() {
  let value = $('note').value.trim()
  if (!value && drawing) value = text.pin
  if (!value && outTime !== null) value = text.range_note
  if (!value || !run) return
  const n = {t: inTime ?? heldAt ?? video.currentTime, text:value}
  if (drawing) {
    n.drawing = drawing
    n.drawing.at = heldAt
  }
  if (outTime !== null) n.end = outTime
  run.typed.push(n)
  $('note').value = ''
  clearMark()
  renderDrafts()
  feedback(text.added + ' / ' + clock(n.t))
}
function fullscreen() {
  if (document.fullscreenElement) document.exitFullscreen().catch(fail)
  else if ($('player').requestFullscreen) $('player').requestFullscreen().catch(fail)
  else if (video.webkitEnterFullscreen) video.webkitEnterFullscreen()
}
$('full').onclick = fullscreen
$('volume').oninput = () => { video.muted = false; video.volume = Number($('volume').value) }
video.onvolumechange = () => { $('volume').value = video.muted ? 0 : video.volume }
$('mic_gain').oninput = () => { if (run?.gain) run.gain.gain.value = Number($('mic_gain').value) }
$('resume').onclick = () => {
  video.currentTime = initialPosition
  $('resume').hidden = true
}
function bookmark() {
  if (!positionDirty || !Number.isFinite(video.duration)) return
  positionDirty = false
  const position = video.ended ? 0 : video.currentTime
  fetch('/position', {method: 'POST', keepalive: true, headers:{'X-Grin-Key': key}, body: JSON.stringify({t:position})})
    .then(r => { if (!r.ok) problem(text.position_failed) }).catch(() => problem(text.position_failed))
}
video.addEventListener('loadedmetadata', () => { fitInk(); video.ontimeupdate() })
new ResizeObserver(fitInk).observe(video)
video.ontimeupdate = () => {
  $('position').textContent = clock(video.currentTime) + ' / ' + clock(video.duration || 0)
  if (video.currentTime > 0 || video.ended) positionDirty = true
  if (playbackEnd !== null && video.currentTime >= playbackEnd) { video.pause(); playbackEnd = null }
}
video.onpause = bookmark
video.onended = () => { positionDirty = true; bookmark() }
video.onseeked = () => { positionDirty = true; bookmark() }
setInterval(bookmark, 5000)
addEventListener('pagehide', bookmark)
$('note').oninput = () => { if (heldAt === null) heldAt = video.currentTime }
$('write').onsubmit = e => { e.preventDefault(); addNote() }
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && e.target === $('note')) return video.focus()
  if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return
  const k = e.key.toLowerCase()
  if (k === 's' && e.shiftKey && run) { e.preventDefault(); end(); return }
  if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return
  if (k === 'f') { e.preventDefault(); fullscreen() }
  else if (k === 'n' && run) { e.preventDefault(); $('note').focus() }
  else if ((k === 'i' || k === 'o') && run) $(k === 'i' ? 'in' : 'out').click()
  else if (k === ' ' && e.target.tagName !== 'BUTTON') { e.preventDefault(); video.paused ? video.play() : video.pause() }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); video.currentTime -= 5 }
  else if (e.key === 'ArrowRight') { e.preventDefault(); video.currentTime += 5 }
})
addEventListener('beforeunload', e => { if (run || pendingStop) e.preventDefault() })

;(async () => {
  text = await api('/text')
  document.documentElement.lang = text.lang
  document.querySelectorAll('[data-t]').forEach(e => { e.textContent = text[e.dataset.t] })
  document.dispatchEvent(new Event('grin-ready'))
  function nativeHint() {
    $('capture').textContent = text.capture_browser
    $('capture').className = 'soft'
  }
  if (window.chrome?.webview || window.pywebview) nativeHint()
  else {
    window.addEventListener('pywebviewready', nativeHint, {once:true})
    const capture = document.createElement('script')
    capture.src = '/capture.js'
    document.body.append(capture)
  }
  $('note').placeholder = text.placeholder
  video.onerror = () => problem(text.no_video)
  video.src = '/video?key=' + encodeURIComponent(key)
  const s = await api('/status')
  $('filename').textContent = s.video
  if (Number.isFinite(s.resume) && s.resume > 0) {
    initialPosition = s.resume
    $('resume').textContent = text.resume + ' ' + clock(s.resume)
    $('resume').hidden = false
  }
  document.title = 'GRIN: ' + s.video
  show(s)
})().catch(fail)
