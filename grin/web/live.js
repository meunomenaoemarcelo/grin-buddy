// Independent complete WebM clips give Live a decodable header without touching the final recording.
'use strict'
let previewEnabled = false
let speechControls, speechStatus, speechHint

document.addEventListener('grin-ready', async () => {
  const container = $('speech')
  if (!container) return
  speechControls = document.createElement('div')
  speechControls.className = 'row'
  speechStatus = document.createElement('p')
  speechStatus.className = 'soft'
  speechStatus.setAttribute('role', 'status')
  const prompt = document.createElement('span')
  prompt.textContent = text.speech_mode
  const live = document.createElement('button'), after = document.createElement('button')
  live.type = after.type = 'button'
  live.textContent = text.speech_live
  after.textContent = text.speech_after
  const choose = enabled => {
    previewEnabled = enabled
    for (const [button, checked] of [[live, enabled], [after, !enabled]]) {
      button.setAttribute('aria-pressed', String(checked))
      button.classList.toggle('main', checked)
    }
  }
  live.onclick = () => choose(true)
  after.onclick = () => choose(false)
  choose(false)
  speechStatus.textContent = speechHint = text.speech_help
  speechControls.append(prompt, live, after)
  container.replaceChildren(speechControls, speechStatus)
  try {
    if (!(await api('/status')).whisper) {
      choose(false)
      live.disabled = true
      speechStatus.textContent = speechHint = text.speech_missing
    }
  } catch (error) { fail(error) }
})

function liveBegin(now) {
  if (!speechControls) return
  speechControls.hidden = true
  speechStatus.textContent = now.stream && speechHint === text.speech_missing ? speechHint : ''
  if (!previewEnabled || !now.stream) return
  speechStatus.textContent = text.speech_wait
  const preview = now.preview = { busy: false, ended: false }
  const unavailable = () => {
    if (preview.ended) return
    liveEnd(now)
    speechControls.hidden = true
    speechStatus.textContent = text.speech_error
  }
  const send = async blob => {
    // Skip a preview if the local model is behind. The continuous recording still includes that audio.
    if (preview.ended || preview.busy || !blob.size) return
    preview.busy = true
    try {
      const result = await api('/live', blob)
      if (preview.ended) return
      if (result.unavailable) return unavailable()
      if (result.text) speechStatus.textContent = text.speech_preview + ' · ' + result.text
    } catch { unavailable() }
    finally { preview.busy = false }
  }
  const start = () => {
    if (preview.ended) return
    try {
      const clip = preview.clip = new MediaRecorder(now.stream, { mimeType: 'audio/webm;codecs=opus' })
      clip.ondataavailable = event => send(event.data)
      clip.onerror = unavailable
      clip.onstop = start
      clip.start()
      preview.timer = setTimeout(() => {
        if (clip.state === 'recording') clip.stop()
      }, 6000)
    } catch { unavailable() }
  }
  start()
}

function liveEnd(now) {
  if (!speechControls) return
  const preview = now.preview
  if (preview) {
    preview.ended = true
    clearTimeout(preview.timer)
    if (preview.clip?.state === 'recording') preview.clip.stop()
  }
  speechControls.hidden = false
  speechStatus.textContent = speechHint
}
