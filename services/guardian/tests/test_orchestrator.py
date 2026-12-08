from guardian.agents.orchestrator import GuardianOrchestrator
from guardian.models.schemas import ActionDecision, PersonaType, RiskLevel, UserProfile

from .test_agents import make_payment


def test_routine_payment_is_allowed():
    dossier = GuardianOrchestrator.evaluate(make_payment(payment_note="lunch"))
    assert dossier.recommended_action == ActionDecision.ALLOW
    assert dossier.risk_level == RiskLevel.LOW


def test_scam_pattern_is_paused():
    dossier = GuardianOrchestrator.evaluate(
        make_payment(
            amount=50000,
            recipient_id="customs.fee@ybl",
            recipient_name="Customs Officer",
            payment_note="urgent customs penalty or arrest",
            user_profile=UserProfile(persona_type=PersonaType.SENIOR_CITIZEN),
        )
    )
    assert dossier.recommended_action in (ActionDecision.PAUSE, ActionDecision.BLOCK)
    assert dossier.composite_risk_score >= 60
    assert dossier.detected_scam_types


def test_registry_block_is_never_averaged_away(monkeypatch):
    from guardian.agents import recipient_agent

    monkeypatch.setattr(
        recipient_agent,
        "lookup_recipient",
        lambda ref: {"risk_level": "CRITICAL_BLOCKED", "account_type": "SAVINGS", "detailed_reasons": ["flagged"]},
    )
    dossier = GuardianOrchestrator.evaluate(make_payment(payment_note="thanks"))
    assert dossier.recommended_action == ActionDecision.BLOCK
    assert dossier.composite_risk_score >= 95.0
