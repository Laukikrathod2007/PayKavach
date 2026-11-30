/* PayKavach landing — header menus + Deepgram Voice Guardian demo.
   Independent of the 3D scene: it never touches #gl or the scroll animation. */
(() => {
  'use strict'

  /* ---------------- Header: scroll state, mega menus, mobile menu ---------------- */
  const header = document.getElementById('pk-header')
  if (header) {
    const onScroll = () => header.classList.toggle('is-scrolled', window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })

    const items = [...header.querySelectorAll('.pk-nav-item')]
    let closeTimer = null
    const closeAll = (except) => items.forEach((it) => {
      if (it === except) return
      it.classList.remove('is-open')
      it.querySelector('.pk-nav-trigger')?.setAttribute('aria-expanded', 'false')
    })
    const open = (it) => {
      clearTimeout(closeTimer)
      closeAll(it)
      it.classList.add('is-open')
      it.querySelector('.pk-nav-trigger')?.setAttribute('aria-expanded', 'true')
    }
    items.forEach((it) => {
      const trigger = it.querySelector('.pk-nav-trigger')
      it.addEventListener('mouseenter', () => open(it))
      it.addEventListener('mouseleave', () => { closeTimer = setTimeout(() => closeAll(), 140) })
      trigger?.addEventListener('click', (e) => {
        e.preventDefault()
        it.classList.contains('is-open') ? closeAll() : open(it)
      })
    })
    document.addEventListener('click', (e) => { if (!header.contains(e.target)) closeAll() })
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeAll(); header.classList.remove('is-mobile-open') } })

    const burger = header.querySelector('.pk-burger')
    burger?.addEventListener('click', () => {
      const openNow = header.classList.toggle('is-mobile-open')
      burger.setAttribute('aria-expanded', String(openNow))
    })
    header.querySelectorAll('.pk-mobile a').forEach((a) => a.addEventListener('click', () => header.classList.remove('is-mobile-open')))

    // Keyboard shortcut: "L" launches the app (ignored while typing).
    document.addEventListener('keydown', (e) => {
      const t = e.target
      if (e.key.toLowerCase() !== 'l' || e.metaKey || e.ctrlKey || e.altKey) return
      if (t && (t.isContentEditable || /^(input|textarea|select)$/i.test(t.tagName))) return
      window.location.href = '/main/'
    })
  }

  /* ---------------- Voice Guardian (Deepgram) ---------------- */
  const consoleEl = document.getElementById('pk-voice-console')
  if (!consoleEl) return

  const $ = (id) => document.getElementById(id)
  const mic = $('pk-mic'), statusEl = $('pk-voice-status'), hint = $('pk-mic-hint')
  const transcriptEl = $('pk-transcript'), note = $('pk-voice-note')
  const verdict = $('pk-verdict'), vTitle = $('pk-verdict-title'), vScore = $('pk-verdict-score'), vText = $('pk-verdict-text')

  let voice = { enabled: false, params: null }
  let stopMic = null
  let finalText = ''

  const LABELS = {
    DIGITAL_ARREST: 'Digital arrest scam',
    ELECTRICITY_BILL: 'Fake electricity disconnection',
    TASK_JOB_SCAM: 'Task / job deposit scam',
    CEO_FRAUD: 'CEO / boss impersonation',
    KYC_BANK_BLOCK: 'Fake KYC / bank block',
    UNKNOWN_SUSPICIOUS: 'Suspicious — verify first',
  }

  const setStatus = (text, live) => {
    statusEl.textContent = text
    consoleEl.classList.toggle('is-live', !!live)
  }

  async function analyze(text) {
    const clean = (text || '').trim()
    if (!clean) return
    transcriptEl.textContent = clean
    vTitle.textContent = 'Analysing…'
    vScore.textContent = ''
    vText.textContent = ''
    verdict.classList.add('show')
    try {
      const res = await fetch('/guardian/incident/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_name: 'User', problem_text: clean, source_channel: 'phone_call' }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const a = await res.json()
      vTitle.textContent = LABELS[a.scam_category] || a.scam_category
      vScore.textContent = `risk ${Math.round(a.risk_score)}/100`
      vScore.classList.toggle('low', a.risk_score < 60)
      vText.textContent = a.immediate_guidance
    } catch (err) {
      vTitle.textContent = 'Could not reach the analyzer'
      vText.textContent = 'The guardian service may be waking up. Try again in a few seconds.'
    }
  }

  async function startDeepgram() {
    const tokenRes = await fetch('/guardian/voice/token', { method: 'POST' })
    if (!tokenRes.ok) throw new Error('Voice service unavailable')
    const { access_token } = await tokenRes.json()
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const qs = new URLSearchParams({ ...(voice.params || {}), interim_results: 'true', endpointing: '400' })
    const socket = new WebSocket(`wss://api.deepgram.com/v1/listen?${qs}`, ['bearer', access_token])
    const recorder = new MediaRecorder(stream)

    recorder.ondataavailable = (e) => { if (e.data.size > 0 && socket.readyState === WebSocket.OPEN) socket.send(e.data) }
    socket.onopen = () => recorder.start(250)
    socket.onmessage = (msg) => {
      let data
      try { data = JSON.parse(msg.data) } catch { return }
      if (data.type !== 'Results') return
      const text = data.channel?.alternatives?.[0]?.transcript || ''
      if (!text) return
      if (data.is_final) finalText = `${finalText} ${text}`.trim()
      transcriptEl.textContent = data.is_final ? finalText : `${finalText} ${text}`.trim()
      if (data.speech_final && finalText) stop(true)
    }
    socket.onerror = () => { note.textContent = 'Deepgram connection failed.'; stop(false) }

    return () => {
      if (recorder.state !== 'inactive') recorder.stop()
      stream.getTracks().forEach((t) => t.stop())
      if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'CloseStream' }))
      socket.close()
    }
  }

  function stop(submit) {
    stopMic?.()
    stopMic = null
    consoleEl.classList.remove('is-listening')
    mic.setAttribute('aria-label', 'Start listening')
    setStatus(voice.enabled ? 'Deepgram ready' : 'Demo mode', voice.enabled)
    const heard = finalText
    finalText = ''
    if (submit && heard) analyze(heard)
  }

  mic.addEventListener('click', async () => {
    if (stopMic) { stop(true); return }
    note.textContent = ''
    if (!voice.enabled) {
      note.textContent = 'Live voice is off on this server — try a sample below.'
      return
    }
    try {
      finalText = ''
      transcriptEl.textContent = ''
      verdict.classList.remove('show')
      consoleEl.classList.add('is-listening')
      mic.setAttribute('aria-label', 'Stop listening')
      setStatus('Listening…', true)
      stopMic = await startDeepgram()
    } catch (err) {
      consoleEl.classList.remove('is-listening')
      setStatus('Deepgram ready', true)
      note.textContent = err && err.name === 'NotAllowedError' ? 'Microphone permission was denied.' : (err.message || 'Could not start the microphone.')
    }
  })

  document.querySelectorAll('.pk-samples [data-sample]').forEach((b) =>
    b.addEventListener('click', () => { if (stopMic) stop(false); analyze(b.dataset.sample) })
  )

  fetch('/guardian/voice/config')
    .then((r) => (r.ok ? r.json() : Promise.reject()))
    .then((cfg) => {
      voice = cfg
      setStatus(cfg.enabled ? 'Deepgram ready' : 'Demo mode', cfg.enabled)
      if (!cfg.enabled) hint.textContent = 'Live voice is not configured on this server. Try one of the samples below.'
    })
    .catch(() => setStatus('Voice service offline', false))

  // Footer status: reflect the real backend health.
  fetch('/healthz').then((r) => {
    const el = document.getElementById('pk-status-text')
    if (el && !r.ok) el.textContent = 'Degraded'
  }).catch(() => {})
})()
