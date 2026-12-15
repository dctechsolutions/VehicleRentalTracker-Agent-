"""Module 3: fuel comparison (deterministic, unit-tested)."""
from config import FUEL_TOLERANCE_L


def fuel_check(fuel_start, fuel_end, km, km_per_l) -> dict:
    """Jitna fuel kam hua vs jitna km ke hisaab se kam hona chahiye tha."""
    used = fuel_start - fuel_end
    expected = km / km_per_l
    gap = used - expected
    return {"used_l": round(used, 1), "expected_l": round(expected, 1),
            "gap_l": round(gap, 1), "suspicious": gap > FUEL_TOLERANCE_L}
