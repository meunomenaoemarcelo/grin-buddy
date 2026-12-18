// GRIN screen recording. Optional and local: nothing here talks to a server.
// The person starts it, picks what to share in the browser's own dialog and saves the WebM themselves.
// Classic script: everything stays inside this function so it cannot clash with app.js.
;(function () {
  'use strict'

  const WORDS = {
    en: {
      start: 'Record screen',
      again: 'Record again',
      privacy: 'Privacy: the recording shows everything in the window or screen you pick, ' +
        'including notifications and private data. It stays in this browser until you save it. ' +
        'Nothing leaves this computer.',
      mic: 'Your microphone is not recorded here. The GRIN player handles it.',
      system_audio: 'Include system audio (if the browser offers it)',
      camera_on: 'Turn on camera',
      camera_off: 'Turn off camera',
      camera_note: 'The camera goes in a corner of the recording. Turn it on before you start.',
      go: 'Choose what to share',
      cancel: 'Cancel',
      waiting: 'Waiting for the browser...',
      rec: 'REC',
      screen: 'screen',
      with_audio: 'system audio',
      with_camera: 'camera',
      stop: 'Stop and save',
      stopping: 'Finishing the file...',
      save: 'Save WebM',
      save_other: 'Save video',
      discard: 'Discard',
      saved_hint: 'The browser saves the file where you choose. Nothing was uploaded.',
      unsaved: 'Not saved yet.',
      sure_discard: 'Discard this recording without saving?',
      unsupported: 'This browser cannot record the screen from this page.',
      cancelled: 'Screen sharing was cancelled. Nothing was recorded.',
      blocked: 'Screen sharing was blocked. Nothing was recorded.',
      no_audio: 'No system audio was shared. Recording the picture only.',
      no_camera: 'Camera unavailable or blocked. Recording without it.',
      failed: 'Recording failed',
      empty: 'Nothing was recorded.',
      other_format: 'This browser cannot make WebM. The file uses its own format.'
    },
    pt: {
      start: 'Gravar tela',
      again: 'Gravar de novo',
      privacy: 'Privacidade: a gravacao mostra tudo na janela ou tela que voce escolher, ' +
        'inclusive notificacoes e dados pessoais. Ela fica so neste navegador ate voce salvar. ' +
        'Nada sai deste computador.',
      mic: 'O microfone nao entra aqui. O player do GRIN cuida dele.',
      system_audio: 'Incluir o som do sistema (se o navegador oferecer)',
      camera_on: 'Ligar camera',
      camera_off: 'Desligar camera',
      camera_note: 'A camera aparece num canto da gravacao. Ligue antes de comecar.',
      go: 'Escolher o que compartilhar',
      cancel: 'Cancelar',
      waiting: 'Esperando o navegador...',
      rec: 'GRAVANDO',
      screen: 'tela',
      with_audio: 'som do sistema',
      with_camera: 'camera',
      stop: 'Parar e salvar',
      stopping: 'Fechando o arquivo...',
      save: 'Salvar WebM',
      save_other: 'Salvar video',
      discard: 'Descartar',
      saved_hint: 'O navegador salva o arquivo onde voce escolher. Nada foi enviado.',
      unsaved: 'Ainda nao foi salvo.',
      sure_discard: 'Descartar esta gravacao sem salvar?',
      unsupported: 'Este navegador nao grava a tela por esta pagina.',
      cancelled: 'O compartilhamento foi cancelado. Nada foi gravado.',
      blocked: 'O compartilhamento foi bloqueado. Nada foi gravado.',
      no_audio: 'Nenhum som do sistema foi compartilhado. Gravando so a imagem.',
      no_camera: 'Camera indisponivel ou bloqueada. Grava sem ela.',
      failed: 'A gravacao falhou',
      empty: 'Nada foi gravado.',
      other_format: 'Este navegador nao gera WebM. O arquivo sai no formato dele.'
    }
  }
  const TYPES = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm;codecs=vp9',
    'video/webm;codecs=vp8', 'video/webm']
  const FPS = 30

  function say(name) {
    return text['capture_' + name]
  }

  function supported() {
    const devices = typeof navigator !== 'undefined' && navigator.mediaDevices
    return !!(devices && typeof devices.getDisplayMedia === 'function' && typeof MediaRecorder === 'function' &&
      typeof Blob === 'function' && typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function')
  }
  function pickType() {
    if (typeof MediaRecorder.isTypeSupported !== 'function') return ''
    for (const type of TYPES) {
      try { if (MediaRecorder.isTypeSupported(type)) return type } catch (e) { /* try the next one */ }
    }
    return ''
  }
  function stamp(date) {
    const two = n => String(n).padStart(2, '0')
    return date.getFullYear() + two(date.getMonth() + 1) + two(date.getDate()) + '-' +
      two(date.getHours()) + two(date.getMinutes()) + two(date.getSeconds())
  }
  const clock = s => String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0')
  const stopAll = stream => { if (stream) stream.getTracks().forEach(t => { try { t.stop() } catch (e) { /* gone */ } }) }

  function make(tag, props, parent) {
    const el = Object.assign(document.createElement(tag), props || {})
    if (parent) parent.append(el)
    return el
  }

  function mount(box) {
    // idle, warn, asking, recording, stopping, done, off
    let state = supported() ? 'idle' : 'off'
    let screen = null, camera = null, recorder = null, chunks = [], type = ''
    let started = 0, ticker = null, painter = null, canvas = null, screenVideo = null
    let file = null, saved = false, message = '', messageKey = '', audioShared = false

    const root = make('div', { className: 'capture' }, box)
    const start = make('button', { type: 'button', className: 'main' }, make('p', { className: 'row' }, root))
    const startRow = start.parentNode

    const warn = make('div', {}, root)
    const privacy = make('p', {}, warn)
    const mic = make('p', { className: 'soft' }, warn)
    const audioLabel = make('label', {}, make('p', {}, warn))
    const audioBox = make('input', { type: 'checkbox' }, audioLabel)
    const audioText = make('span', {}, audioLabel)
    const warnRow = make('p', { className: 'row' }, warn)
    const go = make('button', { type: 'button', className: 'main' }, warnRow)
    const cam = make('button', { type: 'button' }, warnRow)
    const cancel = make('button', { type: 'button' }, warnRow)

    const camNote = make('p', { className: 'soft' }, root)
    const camView = make('video', { muted: true, autoplay: true, playsInline: true }, root)
    camView.setAttribute('aria-hidden', 'true')
    camView.style.maxWidth = '240px'
    camView.style.display = 'block'

    const live = make('p', {}, root)
    live.setAttribute('role', 'timer')   // no announcement every second
    const dot = make('span', { textContent: '\u25CF ' }, live)   // a static dot, never animated
    dot.setAttribute('aria-hidden', 'true')
    dot.style.color = '#d33'
    const liveText = make('span', {}, live)
    const liveRow = make('p', { className: 'row' }, root)
    const stop = make('button', { type: 'button', className: 'main' }, liveRow)
    const camLive = make('button', { type: 'button' }, liveRow)

    const done = make('div', {}, root)
    const doneRow = make('p', { className: 'row' }, done)
    const link = make('a', { className: 'main' }, doneRow)
    const discard = make('button', { type: 'button' }, doneRow)
    const doneHint = make('p', { className: 'soft' }, done)

    const note = make('p', {}, root)
    note.setAttribute('role', 'alert')

    function tell(key, extra) { messageKey = key || ''; message = extra || '' }

    function paint() {
      start.textContent = say(file && saved ? 'again' : 'start')
      startRow.hidden = !(state === 'idle' || (state === 'done' && saved))
      warn.hidden = !(state === 'warn' || state === 'asking')
      privacy.textContent = say('privacy')
      mic.textContent = say('mic')
      audioText.textContent = ' ' + say('system_audio')
      audioBox.disabled = state === 'asking'
      go.textContent = say(state === 'asking' ? 'waiting' : 'go')
      go.disabled = state === 'asking'
      cancel.textContent = say('cancel')
      cancel.disabled = state === 'asking'
      cam.textContent = say(camera ? 'camera_off' : 'camera_on')
      cam.disabled = state === 'asking'

      const recording = state === 'recording' || state === 'stopping'
      camNote.hidden = !camera
      camNote.textContent = say('camera_note')
      camView.hidden = !camera
      live.hidden = !recording
      liveRow.hidden = !recording
      stop.textContent = say('stop')
      stop.disabled = state === 'stopping'
      camLive.textContent = say('camera_off')
      camLive.hidden = !(state === 'recording' && camera)
      if (recording) {
        const parts = [say('screen')]
        if (audioShared) parts.push(say('with_audio'))
        if (camera) parts.push(say('with_camera'))
        liveText.textContent = state === 'stopping' ? say('stopping')
          : say('rec') + ' ' + clock(Math.floor((Date.now() - started) / 1000)) + ' (' + parts.join(' + ') + ')'
      } else liveText.textContent = ''

      done.hidden = !(state === 'done' && file)
      if (file) {
        link.textContent = say(file.webm ? 'save' : 'save_other') + ' (' + (file.size / 1048576).toFixed(1) + ' MB)'
        discard.textContent = say('discard')
        discard.hidden = saved
        doneHint.textContent = (saved ? '' : say('unsaved') + ' ') + say('saved_hint') +
          (file.webm ? '' : ' ' + say('other_format'))
      }
      const text = messageKey ? say(messageKey) + (message ? ': ' + message : '') : ''
      note.textContent = text
      note.hidden = !text
    }

    function dropFile() {
      if (file) { try { URL.revokeObjectURL(file.url) } catch (e) { /* already gone */ } }
      file = null
      saved = false
      link.removeAttribute('href')
    }

    function stopCamera() {
      stopAll(camera)
      camera = null
      camView.srcObject = null
    }

    // Release everything this page asked the browser for. Safe to call more than once.
    function release() {
      clearInterval(ticker); ticker = null
      clearInterval(painter); painter = null
      stopAll(screen); screen = null
      stopCamera()
      if (screenVideo) { screenVideo.srcObject = null; screenVideo = null }
      canvas = null
    }

    function turnCameraOn() {
      if (camera || state === 'asking') return
      const devices = navigator.mediaDevices
      if (!devices || typeof devices.getUserMedia !== 'function') { tell('no_camera'); return paint() }
      tell('')
      devices.getUserMedia({ video: { width: { ideal: 640 }, height: { ideal: 360 } }, audio: false }).then(stream => {
        if (!['warn', 'asking', 'recording'].includes(state) || (state === 'recording' && !canvas)) {
          stopAll(stream)   // the moment passed; never keep a camera nobody is using
          return
        }
        camera = stream
        camView.srcObject = stream
        const playing = camView.play && camView.play()
        if (playing && playing.catch) playing.catch(() => {})
        stream.getVideoTracks().forEach(t => t.addEventListener('ended', () => { if (camera === stream) { stopCamera(); paint() } }))
        paint()
      }, () => { tell('no_camera'); paint() })
    }

    // Draw the screen with the camera in the bottom right corner.
    function composite(display) {
      const track = display.getVideoTracks()[0]
      const settings = (track && track.getSettings && track.getSettings()) || {}
      canvas = document.createElement('canvas')
      canvas.width = settings.width || 1280
      canvas.height = settings.height || 720
      const context = canvas.getContext('2d')
      screenVideo = make('video', { muted: true, playsInline: true })
      screenVideo.srcObject = display
      const playing = screenVideo.play && screenVideo.play()
      if (playing && playing.catch) playing.catch(() => {})
      const draw = () => {
        if (!canvas || !screenVideo) return
        if (screenVideo.videoWidth && (screenVideo.videoWidth !== canvas.width || screenVideo.videoHeight !== canvas.height)) {
          canvas.width = screenVideo.videoWidth
          canvas.height = screenVideo.videoHeight
        }
        context.drawImage(screenVideo, 0, 0, canvas.width, canvas.height)
        if (camera && camView.videoWidth) {
          const w = Math.round(canvas.width * 0.22)
          const h = Math.round(w * camView.videoHeight / camView.videoWidth)
          const margin = Math.round(canvas.width * 0.015)
          context.drawImage(camView, canvas.width - w - margin, canvas.height - h - margin, w, h)
        }
      }
      draw()
      painter = setInterval(draw, Math.round(1000 / FPS))
      const out = canvas.captureStream(FPS)
      display.getAudioTracks().forEach(t => out.addTrack(t))
      return out
    }

    function finish() {
      const kind = (recorder && recorder.mimeType) || type || 'video/webm'
      const parts = chunks
      chunks = []
      recorder = null
      release()
      const blob = new Blob(parts, { type: kind })
      if (!blob.size) {
        state = 'idle'
        if (!messageKey) tell('empty')
        return paint()
      }
      const webm = /webm/i.test(kind)
      const extension = webm ? 'webm' : /mp4/i.test(kind) ? 'mp4' : /ogg/i.test(kind) ? 'ogv' : 'video'
      file = { url: URL.createObjectURL(blob), size: blob.size, webm: webm }
      saved = false
      link.href = file.url
      link.download = 'grin-capture-' + stamp(new Date()) + '.' + extension
      state = 'done'
      paint()
    }

    function end() {
      if (state !== 'recording') return
      state = 'stopping'
      clearInterval(ticker); ticker = null
      paint()
      if (recorder && recorder.state !== 'inactive') {
        try { recorder.stop(); return } catch (e) { /* fall through and keep what exists */ }
      }
      finish()
    }

    function record(display) {
      screen = display
      audioShared = display.getAudioTracks().length > 0
      if (audioBox.checked && !audioShared) tell('no_audio')
      let stream = display
      try {
        if (camera) stream = composite(display)
      } catch (e) {
        clearInterval(painter); painter = null; canvas = null; screenVideo = null
        stopCamera()
        tell('no_camera')
        stream = display
      }
      type = pickType()
      try {
        try { recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined) }
        catch (e) { type = ''; recorder = new MediaRecorder(stream) }
        chunks = []
        const mine = recorder
        mine.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data) }
        mine.onstop = () => { if (recorder === mine) finish() }
        mine.onerror = e => {
          tell('failed', (e && e.error && e.error.name) || '')
          if (state === 'recording') end()
        }
        mine.start(1000)
      } catch (e) {
        recorder = null
        release()
        state = 'idle'
        tell('failed', e && e.name || '')
        return paint()
      }
      display.getVideoTracks().forEach(t => t.addEventListener('ended', end))   // the browser's own "stop sharing"
      started = Date.now()
      state = 'recording'
      ticker = setInterval(paint, 1000)
      paint()
    }

    function ask() {
      if (state !== 'warn') return
      state = 'asking'
      tell('')
      paint()
      let pending
      try {
        // Called straight from the click, so the browser still sees the person's gesture.
        pending = navigator.mediaDevices.getDisplayMedia({ video: { frameRate: FPS }, audio: !!audioBox.checked })
      } catch (e) {
        pending = Promise.reject(e)
      }
      Promise.resolve(pending).then(display => {
        if (state !== 'asking') { stopAll(display); return }
        record(display)
      }, e => {
        state = 'warn'
        const name = e && e.name
        tell(name === 'NotAllowedError' || name === 'AbortError' ? 'cancelled' : name === 'SecurityError' ? 'blocked' : 'failed',
          name === 'NotAllowedError' || name === 'AbortError' || name === 'SecurityError' ? '' : name || '')
        paint()
      })
    }

    start.addEventListener('click', () => {
      if (state === 'idle' || (state === 'done' && saved)) {
        dropFile()
        tell('')
        state = 'warn'
        paint()
      }
    })
    go.addEventListener('click', ask)
    cancel.addEventListener('click', () => {
      if (state !== 'warn') return
      stopCamera()
      tell('')
      state = file ? 'done' : 'idle'
      paint()
    })
    cam.addEventListener('click', () => { if (camera) { stopCamera(); paint() } else turnCameraOn() })
    camLive.addEventListener('click', () => { stopCamera(); paint() })
    stop.addEventListener('click', end)
    link.addEventListener('click', () => {
      if (!file) return
      saved = true
      tell('')
      setTimeout(paint, 0)
    })
    discard.addEventListener('click', () => {
      if (!file) return
      if (!saved && typeof confirm === 'function' && !confirm(say('sure_discard'))) return
      dropFile()
      tell('')
      state = 'idle'
      paint()
    })

    addEventListener('beforeunload', e => {
      if (['asking', 'recording', 'stopping'].includes(state) || (file && !saved)) {
        e.preventDefault()
        e.returnValue = ''
      }
    })
    addEventListener('pagehide', e => {
      if (e && e.persisted) return
      if (recorder) { recorder.onstop = null; try { recorder.stop() } catch (err) { /* gone */ } }
      recorder = null
      release()
      dropFile()
    })

    if (typeof MutationObserver === 'function') {
      new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] })
    }
    if (state === 'off') tell('unsupported')
    paint()
  }

  function boot() {
    const box = document.getElementById('capture')
    if (box && !box.dataset.grinCapture) {
      box.dataset.grinCapture = '1'
      mount(box)
    }
    return !!box
  }
  if (!boot() && document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true })
})()
