"""Module 4: graph ka shared state (har rental thread ka apna)."""
import operator
from typing import Annotated, TypedDict


class RentalState(TypedDict, total=False):
    car_id: str
    renter_id: str
    phase: str                 # "active" -> "returned" -> "closed"
    event: dict                # abhi aaya hua event
    last_event_type: str
    days: int
    expected_return_hour: float
    fuel_start: float
    fuel_end: float
    odo_start: float
    odo_end: float
    late_hours: float
    alerts: Annotated[list[str], operator.add]  # reducer: naye alerts purano mein JUD jate hain
    fuel_report: dict
    bill: dict
    owner_decision: str
    risk: dict
