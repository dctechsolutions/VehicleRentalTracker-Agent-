"""Module 3: rental bill (deterministic, unit-tested)."""
from config import RATES, FUEL_PRICE_PER_L


def rental_bill(days: int, km: float, late_hours: float, fuel_missing_l: float) -> dict:
    free_km = days * RATES["free_km_per_day"]
    extra_km = max(0.0, km - free_km)
    bill = {
        "rent": days * RATES["per_day"],
        "extra_km": round(extra_km * RATES["per_extra_km"]),
        "late_fee": round(max(0.0, late_hours) * RATES["late_per_hour"]),
        "fuel_refill": round(max(0.0, fuel_missing_l) * FUEL_PRICE_PER_L),
    }
    bill["total"] = sum(bill.values())
    return bill
