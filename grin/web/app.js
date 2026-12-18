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
  if (run) return
  problem('')
  let stream = null
  if (withVoice) {
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }) }
    catch { problem(text.no_mic) }
  }
  try { await api('/start', {}) } catch (e) { stream?.getTracks().forEach(t => t.stop()); return fail(e) }
  const now = run = { t0: performance.now(), track: [], typed: [], stream, sending: Promise.resolve() }
  if (stream) {
    const recorder = now.recorder = new MediaRecorder(stream, { mimeType: 'audio/webm;codecs=opus' })
    recorder.ondataavailable = e => {
      if (e.data.size) now.sending = now.sending.then(() => api('/audio', e.data)).catch(fail)
    }
    recorder.onstart = () => { now.t0 = performance.now(); now.track = []; sample() }
    recorder.start(4000)
    const audio = now.audio = new AudioContext()
    const meter = audio.createAnalyser()
    audio.createMediaStreamSource(stream).connect(meter)
    const wave = new Float32Array(meter.fftSize)
    now.meter = setInterval(() => {
      meter.getFloatTimeDomainData(wave)
      const level = Math.sqrt(wave.reduce((a, b) => a + b * b, 0) / wave.length)
      $('meter').firstElementChild.style.transform = `scaleX(${Math.min(1, level * 8)})`
    }, 250)
  }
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
  sample()
  run = null
  clearInterval(now.sampler); clearInterval(now.meter)
  video.pause()
  $('stop').hidden = $('write').hidden = $('live').hidden = true
  if (now.recorder) {
    await new Promise(resolve => { now.recorder.onstop = resolve; now.recorder.stop() })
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
    time.onclick = () => { video.currentTime = n.t }
    const input = Object.assign(document.createElement('input'), { value: n.text, maxLength: 1000 })
    input.setAttribute('aria-label', clock(n.t))
    input.oninput = () => { n.text = input.value }
    const drop = Object.assign(document.createElement('button'), { textContent: text.remove, type: 'button' })
    drop.onclick = () => { notes.splice(i, 1); drawNotes() }
    row.append(time, input, drop)
    return row
  }))
  if (!notes.length) $('notes').append(Object.assign(document.createElement('li'), { textContent: text.none }))
}
function show(s) {
  const busy = ['transcribing', 'saving'].includes(s.state), editable = s.state === 'edit' || s.state === 'saved'
  $('result').hidden = !busy && !editable
  $('record').hidden = $('typed').hidden = busy || editable
  $('wait').hidden = !busy
  $('form').hidden = !editable
  $('saved').hidden = s.state !== 'saved'
  $('pending-frames').hidden = !s.pending_frames
  if (s.pending_frames) $('pending-frames').textContent = text.pending_frames.replace('{count}', s.pending_frames)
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
$('again').onclick = () => { $('result').hidden = true; $('record').hidden = $('typed').hidden = false; video.currentTime = 0; scrollTo(0, 0) }
$('save').onclick = async () => {
  problem('')
  $('save').disabled = true
  try { show(await api('/save', { notes, fps: parseFloat($('fps').value.replace(',', '.')), start: $('start').value })) } catch (e) { fail(e) }
  $('save').disabled = false
}
let heldAt = null
$('note').oninput = () => { if (heldAt === null) heldAt = video.currentTime }   // the moment you started typing
$('write').onsubmit = e => {
  e.preventDefault()
  const value = $('note').value.trim()
  if (value && run) {
    run.typed.push({ t: heldAt ?? video.currentTime, text: value })
    $('count').textContent = run.typed.length
  }
  $('note').value = ''
  heldAt = null
}
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && e.target === $('note')) return video.focus()
  if (e.ctrlKey || e.metaKey || e.altKey || /INPUT|BUTTON|VIDEO/.test(e.target.tagName) && !(e.target === video && e.key === 'n')) return
  if (e.key === ' ') { e.preventDefault(); video.paused ? video.play() : video.pause() }
  else if (e.key === 'ArrowLeft') video.currentTime -= 5
  else if (e.key === 'ArrowRight') video.currentTime += 5
  else if (e.key.toLowerCase() === 'n' && run) { e.preventDefault(); $('note').focus() }
})
addEventListener('beforeunload', e => { if (run || pendingStop) e.preventDefault() })

;(async () => {
  text = await api('/text')
  document.documentElement.lang = text.lang
  document.querySelectorAll('[data-t]').forEach(e => { e.textContent = text[e.dataset.t] })
  $('note').placeholder = text.placeholder
  video.onerror = () => problem(text.no_video)
  video.src = '/video?key=' + encodeURIComponent(key)
  const s = await api('/status')
  document.title = 'GRIN: ' + s.video
  show(s)
})().catch(fail)
