/**
 * Backend client for the PayKavach frontend.
 *
 * In dev, Vite proxies:
 *   /guardian/*        -> Guardian API (services/guardian, port 8001)
 *   /api/ecosystem/*   -> Ecosystem risk engine (services/engine, port 8000)
 * Override with VITE_GUARDIAN_URL / VITE_ECOSYSTEM_URL for other setups.
 */

const GUARDIAN = import.meta.env.VITE_GUARDIAN_URL || '/guardian'
const ECOSYSTEM = import.meta.env.VITE_ECOSYSTEM_URL || '/api/ecosystem'

async function request(base, path, { method = 'GET', body, timeoutMs = 8000 } = {}) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    const res = await fetch(`${base}${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: ctrl.signal,
    })
    if (!res.ok) throw new Error(`${method} ${path} failed: ${res.status}`)
    return await res.json()
  } finally {
    clearTimeout(timer)
  }
}

export const guardianApi = {
  health: () => request(GUARDIAN, '/health', { timeoutMs: 3000 }),
  analyze: (payment) => request(GUARDIAN, '/analyze', { method: 'POST', body: payment }),
  ariaVideo: (transactionId) =>
    request(GUARDIAN, '/aria/video', { method: 'POST', body: { transaction_id: transactionId } }),
  emergencyCall: (transactionId, phoneNumber) =>
    request(GUARDIAN, '/aria/call', {
      method: 'POST',
      body: { transaction_id: transactionId, phone_number: phoneNumber || null },
    }),
  voiceConfig: () => request(GUARDIAN, '/voice/config', { timeoutMs: 3000 }),
  voiceToken: () => request(GUARDIAN, '/voice/token', { method: 'POST' }),
  voiceAsk: (question, transactionId) =>
    request(GUARDIAN, '/voice/ask', {
      method: 'POST',
      body: { question, transaction_id: transactionId || null },
    }),
  recordDecision: (transactionId, action, reason = '') =>
    request(GUARDIAN, `/decision/${encodeURIComponent(transactionId)}`, {
      method: 'POST',
      body: { action, reason },
    }),
}

export const ecosystemApi = {
  lookup: (ref) => request(ECOSYSTEM, `/public/lookup/${encodeURIComponent(ref)}`, { timeoutMs: 3000 }),
}

// Agent weights must match services/guardian/agents/orchestrator.py
const AGENT_WEIGHTS = { intent_signals: 0.45, recipient_signals: 0.35, txn_signals: 0.2 }

// Guardian returns ALLOW / VERIFY / PAUSE / BLOCK; the UI's intervention flow uses CHALLENGE for VERIFY.
const ACTION_MAP = { ALLOW: 'ALLOW', VERIFY: 'CHALLENGE', PAUSE: 'PAUSE', BLOCK: 'BLOCK' }

/** Convert a Guardian RiskDossier into the shape the simulator UI already renders. */
export function dossierToAnalysis(dossier) {
  const factors = []
  for (const [key, weight] of Object.entries(AGENT_WEIGHTS)) {
    const signal = dossier[key]
    if (!signal || !signal.flagged || signal.risk_score <= 0) continue
    const findings = signal.findings.length ? signal.findings : [signal.agent_name]
    const share = (signal.risk_score * weight) / findings.length
    findings.forEach((f) => factors.push({ name: f, weight: Math.round(share) }))
  }
  return {
    score: Math.round(dossier.composite_risk_score),
    riskLevel: dossier.risk_level,
    action: ACTION_MAP[dossier.recommended_action] || dossier.recommended_action,
    factors,
    dossier,
    source: 'guardian',
  }
}
