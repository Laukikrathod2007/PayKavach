from guardian.agents.incident_agent import IncidentAnalyzer
from guardian.models.schemas import ProblemUploadRequest, RiskLevel


def classify(text):
    return IncidentAnalyzer.analyze_uploaded_problem(ProblemUploadRequest(problem_text=text))


def test_digital_arrest_is_detected():
    res = classify("Caller said he is from CBI and I will be arrested unless I pay Rs 50,000")
    assert res.scam_category == "DIGITAL_ARREST"
    assert res.risk_level == RiskLevel.CRITICAL
    assert res.demanded_amount == "rs 50,000"


def test_keywords_do_not_match_inside_other_words():
    res = classify("Thanks for the courtesy call, I drove 20 kilometers to the shop")
    assert res.scam_category == "UNKNOWN_SUSPICIOUS"


def test_multi_word_phrase_still_matches():
    res = classify("They said there will be a power cut tonight unless I pay")
    assert res.scam_category == "ELECTRICITY_BILL"


def test_inflected_keywords_still_match():
    assert classify("You will be arrested today").scam_category == "DIGITAL_ARREST"
    assert classify("Your supply gets disconnected tonight").scam_category == "ELECTRICITY_BILL"
