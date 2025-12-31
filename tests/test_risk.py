from decimal import Decimal

from backpack_lending.risk import evaluate_margin_liquidation_risk


def test_risk_true_when_margin_fraction_below_threshold():
    summary = {"borrowLiability": "1", "marginFraction": "0.045", "mmf": "0.04"}
    res = evaluate_margin_liquidation_risk(summary, multiplier=Decimal("1.2"))
    assert res.is_risky is True


def test_risk_false_when_margin_fraction_above_threshold():
    summary = {"borrowLiability": "1", "marginFraction": "0.05", "mmf": "0.04"}
    res = evaluate_margin_liquidation_risk(summary, multiplier=Decimal("1.2"))
    assert res.is_risky is False


def test_risk_false_when_no_borrow_liability():
    summary = {"borrowLiability": "0", "marginFraction": "0.01", "mmf": "0.02"}
    res = evaluate_margin_liquidation_risk(summary, multiplier=Decimal("1.2"))
    assert res.is_risky is False
    assert res.reason == "borrowLiability <= 0"


def test_risk_false_when_margin_fraction_missing():
    summary = {"borrowLiability": "1", "mmf": "0.02"}
    res = evaluate_margin_liquidation_risk(summary, multiplier=Decimal("1.2"))
    assert res.is_risky is False
    assert res.reason == "marginFraction missing"



