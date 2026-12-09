"""
PayKavach Guardian — FastAPI Server
Exposes the full multi-agent pipeline, TruGen video sessions,
and Vapi emergency calls over HTTP.

Run with:
    uvicorn guardian.main:app --reload --port 8000
"""

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import logging
import uuid

from .models.schemas import (
    PaymentRequest, RiskDossier,
    ProblemUploadRequest, IncidentAnalysis,
    EmergencyCallRequest, EmergencyCallResponse,
    TruGenSessionResponse, UserProfile, ActionDecision
)
from .agents.orchestrator import GuardianOrchestrator
from .agents.incident_agent import IncidentAnalyzer
from .services.trugen import TruGenService
from .services.vapi import VapiService
from .services.redis_client import SessionStore
from .services import deepgram
from .config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="PayKavach Guardian API",
    description="Real-Time Payment Scam Interception — PayKavach",
    version="1.0.0",
)

# ── CORS — allow frontend on localhost:3000 ─────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.cors_origin, "http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ────────────────────────────────────────────────────────────────────────────
# HEALTH
# ────────────────────────────────────────────────────────────────────────────

def _is_real_key(value: Optional[str]) -> bool:
    """True for a real credential; False for unset, empty or placeholder (dev_/your_) values."""
    return bool(value) and not value.startswith(("dev_", "your_"))


@app.get("/health")
def health():
    return {
        "status": "operational",
        "service": "PayKavach Guardian",
        "vapi_configured": _is_real_key(settings.vapi_api_key),
        "trugen_configured": _is_real_key(settings.trugen_api_key),
        "deepgram_configured": deepgram.is_configured(),
    }


# ────────────────────────────────────────────────────────────────────────────
# CORE: ANALYZE A PAYMENT
# POST /analyze
# ────────────────────────────────────────────────────────────────────────────

@app.post("/analyze", response_model=RiskDossier)
def analyze_payment(payment: PaymentRequest):
    # Sync handler: FastAPI runs it in a worker thread, so the blocking
    # ecosystem lookup inside RecipientAgent doesn't stall the event loop.
    """
    Main endpoint — runs the full 3-agent pipeline and returns a RiskDossier.
    Called by the frontend Payment Simulator on every submission.
    """
    try:
        logger.info(f"Analyzing payment {payment.transaction_id} — ₹{payment.amount} to {payment.recipient_name}")
        dossier = GuardianOrchestrator.evaluate(payment)
        SessionStore.save_dossier(dossier)
        return dossier
    except Exception as e:
        logger.exception(f"Analysis failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error while processing the request")


# ────────────────────────────────────────────────────────────────────────────
# TRUGEN: LAUNCH VIDEO AVATAR SESSION
# POST /aria/video
# ────────────────────────────────────────────────────────────────────────────

@app.post("/aria/video", response_model=TruGenSessionResponse)
async def launch_video_guardian(request: EmergencyCallRequest):
    """
    Retrieves the stored dossier for a transaction and launches
    a TruGen AI video avatar session pre-loaded with full context.
    Returns the iframe embed URL for the frontend to display.
    """
    dossier = SessionStore.get_dossier(request.transaction_id)
    if not dossier:
        raise HTTPException(status_code=404, detail=f"No dossier found for transaction {request.transaction_id}")

    try:
        session = await TruGenService.create_guardian_session(dossier)
        logger.info(f"TruGen session created: {session.session_id} → {session.conversation_url}")
        return session
    except Exception as e:
        logger.exception(f"TruGen session creation failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error while processing the request")


# ────────────────────────────────────────────────────────────────────────────
# VAPI: TRIGGER EMERGENCY PHONE CALL
# POST /aria/call
# ────────────────────────────────────────────────────────────────────────────

@app.post("/aria/call", response_model=EmergencyCallResponse)
async def trigger_emergency_call(request: EmergencyCallRequest):
    """
    Triggers an outbound emergency phone call via Vapi AI to the user's
    registered phone number, with Aria pre-briefed on the exact threat context.
    """
    dossier = SessionStore.get_dossier(request.transaction_id)
    if not dossier:
        raise HTTPException(status_code=404, detail=f"No dossier found for transaction {request.transaction_id}")

    try:
        result = await VapiService.trigger_emergency_call(
            dossier,
            target_phone=request.phone_number or dossier.user_phone
        )
        logger.info(f"Vapi call triggered: {result.call_id} → {result.phone_number}")
        return result
    except Exception as e:
        logger.exception(f"Vapi call failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error while processing the request")


# ────────────────────────────────────────────────────────────────────────────
# INCIDENT: ANALYZE UPLOADED PROBLEM TEXT
# POST /incident/analyze
# ────────────────────────────────────────────────────────────────────────────

@app.post("/incident/analyze", response_model=IncidentAnalysis)
async def analyze_incident(request: ProblemUploadRequest):
    """
    Accepts raw problem text from a user (SMS, WhatsApp chat, email).
    Classifies the scam type, extracts demanded amount, builds TruGen prompt.
    """
    try:
        analysis = IncidentAnalyzer.analyze_uploaded_problem(request)
        return analysis
    except Exception as e:
        logger.exception(f"Incident analysis failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error while processing the request")


@app.post("/incident/video", response_model=TruGenSessionResponse)
async def launch_incident_video(request: ProblemUploadRequest):
    """
    One-shot endpoint: analyze uploaded problem AND immediately launch
    the TruGen video session with Aria's opening speech.
    """
    try:
        analysis = IncidentAnalyzer.analyze_uploaded_problem(request)
        session = await TruGenService.create_incident_video_session(analysis)
        return session
    except Exception as e:
        logger.exception(f"Incident video launch failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error while processing the request")


# ────────────────────────────────────────────────────────────────────────────
# DECISION: UPDATE FINAL HUMAN DECISION
# POST /decision/{transaction_id}
# ────────────────────────────────────────────────────────────────────────────

class DecisionUpdate(BaseModel):
    action: ActionDecision
    reason: Optional[str] = Field("", max_length=500)

@app.post("/decision/{transaction_id}")
def update_decision(transaction_id: str, body: DecisionUpdate):
    """
    Records the human's final override decision after the intervention.
    """
    if not SessionStore.update_decision(transaction_id, body.action.value, body.reason or ""):
        raise HTTPException(status_code=404, detail=f"No dossier found for transaction {transaction_id}")
    return {"status": "recorded", "transaction_id": transaction_id, "action": body.action.value}


# ────────────────────────────────────────────────────────────────────────────
# VOICE GUARDIAN (Deepgram speech-to-text)
# ────────────────────────────────────────────────────────────────────────────

MAX_AUDIO_BYTES = 25 * 1024 * 1024


@app.get("/voice/config")
def voice_config():
    """Tells the frontend whether live speech-to-text is available and how to open the stream."""
    return {"enabled": deepgram.is_configured(), "params": deepgram.listen_params()}


@app.post("/voice/token")
async def voice_token():
    """Short-lived Deepgram JWT for the browser. The API key itself never leaves the server."""
    if not deepgram.is_configured():
        raise HTTPException(status_code=503, detail="Deepgram is not configured")
    try:
        return await deepgram.create_temp_token()
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.post("/voice/transcribe", response_model=IncidentAnalysis)
async def voice_transcribe(request: Request, user_name: str = Query("User", max_length=100)):
    """Upload a recorded scam call (raw audio body) → Deepgram transcript → scam classification."""
    if not deepgram.is_configured():
        raise HTTPException(status_code=503, detail="Deepgram is not configured")
    # Reject oversized uploads from the declared length before buffering the body.
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio larger than 25 MB")
    audio = await request.body()
    if not audio:
        raise HTTPException(status_code=400, detail="Empty audio body")
    if len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio larger than 25 MB")
    try:
        transcript = await deepgram.transcribe(audio, request.headers.get("content-type"))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    if not transcript.strip():
        raise HTTPException(status_code=422, detail="No speech detected in the recording")
    return IncidentAnalyzer.analyze_uploaded_problem(
        ProblemUploadRequest(user_name=user_name, problem_text=transcript, source_channel="phone_call")
    )


class VoiceQuestion(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    transaction_id: Optional[str] = Field(None, max_length=128)


@app.post("/voice/ask")
def voice_ask(body: VoiceQuestion):
    """Answer a spoken question using the transaction's real risk dossier (deterministic, no LLM)."""
    q = body.question.lower()
    d = SessionStore.get_dossier(body.transaction_id) if body.transaction_id else None
    if not d:
        return {"answer": (
            "I don't have a payment to look at yet. Run Analyze Payment first, then ask me about it. "
            "In general: never pay anyone who calls you claiming to be police, CBI, customs or your bank."
        )}

    findings = d.intent_signals.findings + d.recipient_signals.findings + d.txn_signals.findings
    flagged = [f for s in (d.intent_signals, d.recipient_signals, d.txn_signals) if s.flagged for f in s.findings]
    action = d.recommended_action.value
    verdict = {
        "BLOCK": "I have blocked this payment. Please do not try to send it another way.",
        "PAUSE": "I have paused this payment because it looks like a scam.",
        "VERIFY": "This payment needs a second look before you send it.",
        "ALLOW": "This payment looks routine.",
    }[action]

    if any(w in q for w in ("why", "reason", "risky", "risk", "kyon", "kyun")):
        reasons = "; ".join((flagged or findings)[:3]) or "no strong warning signs"
        answer = f"The risk score is {d.composite_risk_score:.0f} out of 100. The main reasons: {reasons}."
    elif any(w in q for w in ("what should", "what do", "kya karu", "help", "next")):
        answer = (
            f"{verdict} Hang up on anyone pressuring you, and call the person or company back on a number "
            "you already know. If money was already sent, call the cyber crime helpline 1930 right away."
        )
    elif any(w in q for w in ("police", "cbi", "arrest", "customs", "court", "fine")):
        answer = ("Real police, CBI, customs or courts never collect fines over UPI or a phone call. "
                  "Anyone demanding that is a scammer. Hang up and call 1930 if you feel threatened.")
    else:
        answer = (f"{verdict} You are sending ₹{d.amount:,.0f} to {d.recipient_name}. "
                  f"Risk score {d.composite_risk_score:.0f} out of 100. Ask me 'why' for the reasons.")
    return {"answer": answer, "action": action, "risk_score": d.composite_risk_score}


@app.get("/dossier/{transaction_id}", response_model=RiskDossier)
def get_dossier(transaction_id: str):
    """Retrieve stored dossier for a transaction."""
    dossier = SessionStore.get_dossier(transaction_id)
    if not dossier:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return dossier
