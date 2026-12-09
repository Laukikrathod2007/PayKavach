from guardian.agents.intent_agent import IntentAgent
from guardian.agents.recipient_agent import RecipientAgent
from guardian.agents.txn_agent import TransactionAgent
from guardian.models.schemas import PaymentRequest, PersonaType, UserProfile


def make_payment(**overrides) -> PaymentRequest:
    data = dict(transaction_id="t1", amount=500.0, recipient_id="friend@okaxis", recipient_name="Friend")
    data.update(overrides)
    return PaymentRequest(**data)


def test_intent_flags_coercion_and_urgency():
    sig = IntentAgent.analyze(make_payment(payment_note="URGENT customs penalty, police case"))
    assert sig.flagged
    assert sig.metadata["coercion_terms"]
    assert sig.metadata["urgency_terms"]


def test_intent_scores_vulnerable_persona_higher():
    note = "pay customs fee"
    general = IntentAgent.analyze(make_payment(payment_note=note))
    senior = IntentAgent.analyze(
        make_payment(payment_note=note, user_profile=UserProfile(persona_type=PersonaType.SENIOR_CITIZEN))
    )
    assert senior.risk_score > general.risk_score


def test_intent_clean_note_is_not_flagged():
    sig = IntentAgent.analyze(make_payment(payment_note="dinner split"))
    assert not sig.flagged
    assert sig.risk_score == 0.0


def test_intent_large_payment_without_note_is_penalised():
    assert IntentAgent.analyze(make_payment(amount=50000, payment_note="")).risk_score == 15.0


def test_txn_amount_far_above_history_is_flagged():
    sig = TransactionAgent.analyze(make_payment(amount=100000))
    assert sig.flagged


def test_txn_normal_amount_is_low_risk():
    sig = TransactionAgent.analyze(make_payment(amount=800))
    assert not sig.flagged
    assert sig.risk_score == 5.0


def test_recipient_trusted_counterparty_short_circuits():
    profile = UserProfile(frequent_counterparties=["friend@okaxis"])
    sig = RecipientAgent.analyze(make_payment(user_profile=profile))
    assert sig.risk_score == 0.0
    assert sig.metadata["trusted_counterparty"] is True


def test_recipient_scam_keyword_and_numeric_vpa_raise_score():
    keyword = RecipientAgent.analyze(make_payment(recipient_id="kyc.refund@ybl"))
    numeric = RecipientAgent.analyze(make_payment(recipient_id="9876543210123@ybl"))
    plain = RecipientAgent.analyze(make_payment())
    assert keyword.risk_score > plain.risk_score
    assert numeric.risk_score > plain.risk_score


def test_recipient_partial_id_is_not_treated_as_trusted():
    profile = UserProfile(frequent_counterparties=["friend@okaxis"])
    for partial in ("friend", "@okaxis", "f"):
        sig = RecipientAgent.analyze(make_payment(recipient_id=partial, user_profile=profile))
        assert not sig.metadata.get("trusted_counterparty"), partial


def test_recipient_trusted_match_ignores_case_and_spaces():
    profile = UserProfile(frequent_counterparties=["Friend@OkAxis"])
    sig = RecipientAgent.analyze(make_payment(recipient_id=" friend@okaxis ", user_profile=profile))
    assert sig.metadata.get("trusted_counterparty") is True
