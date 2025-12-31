from decimal import Decimal

from backpack_lending.imr_mmr import calculate_imr_mmr_pct


def test_calculate_imr_mmr_matches_sample_shape():
    # ユーザーの実例に合わせた形：
    # IMR% ~= liabilitiesValue*imf/netEquity * 100
    # MMR% ~= liabilitiesValue*mmf/netEquity * 100
    summary = {
        "netEquity": "21437.0629919708473",
        "liabilitiesValue": "18876.3687205497302",
        "imf": "1",
        "mmf": "0.0500141430077175326898116895",
    }
    out = calculate_imr_mmr_pct(summary)
    # IMRは約88%
    assert out.imr_pct.quantize(Decimal("0.01")) == Decimal("88.05")
    # MMRは約4%
    assert out.mmr_pct.quantize(Decimal("0.01")) == Decimal("4.40")


