"""Module 5: long-term memory (InMemoryStore). Saare threads isay share karte hain."""
from langgraph.store.memory import InMemoryStore

from config import CARS

store = InMemoryStore()

NEW_RENTER = {"rentals": 0, "late_count": 0, "fuel_flags": 0, "alerts": 0, "risk_score": 0}


def seed_cars(s=store):
    """Shuru mein config wali gaariyan memory mein daal do."""
    for car_id, info in CARS.items():
        s.put(("cars",), car_id, dict(info))


def get_car(s, car_id) -> dict:
    item = s.get(("cars",), car_id)
    return dict(item.value) if item else {}


def save_car(s, car_id, data: dict):
    s.put(("cars",), car_id, data)


def get_renter(s, renter_id) -> dict:
    item = s.get(("renters",), renter_id)
    return dict(item.value) if item else dict(NEW_RENTER)


def save_renter(s, renter_id, data: dict):
    s.put(("renters",), renter_id, data)


def bump_renter(s, renter_id, field, by=1):
    """Renter ke kisi counter ko 1 barha do (jaise alerts)."""
    r = get_renter(s, renter_id)
    r[field] = r.get(field, 0) + by
    save_renter(s, renter_id, r)
