/**
 * Live microphone → Deepgram streaming speech-to-text.
 * The browser gets a 30-second JWT from the Guardian API (the API key stays server-side),
 * authenticates via the Sec-WebSocket-Protocol header, and streams MediaRecorder chunks.
 * Docs: https://developers.deepgram.com/docs/using-the-sec-websocket-protocol
 */
import { guardianApi } from './api'

export async function startDeepgramMic({ params, onTranscript, onError }) {
  const { access_token } = await guardianApi.voiceToken()
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })

  const qs = new URLSearchParams({ ...params, interim_results: 'true', endpointing: '300' })
  const socket = new WebSocket(`wss://api.deepgram.com/v1/listen?${qs}`, ['bearer', access_token])
  const recorder = new MediaRecorder(stream)

  recorder.ondataavailable = (e) => {
    if (e.data.size > 0 && socket.readyState === WebSocket.OPEN) socket.send(e.data)
  }
  socket.onopen = () => recorder.start(250)
  socket.onmessage = (msg) => {
    try {
      const data = JSON.parse(msg.data)
      if (data.type !== 'Results') return
      const text = data.channel?.alternatives?.[0]?.transcript || ''
      if (text) onTranscript(text, Boolean(data.is_final), Boolean(data.speech_final))
    } catch { /* ignore non-JSON frames */ }
  }
  socket.onerror = () => onError?.(new Error('Deepgram connection failed'))

  return function stop() {
    if (recorder.state !== 'inactive') recorder.stop()
    stream.getTracks().forEach((t) => t.stop())
    if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'CloseStream' }))
    socket.close()
  }
}
