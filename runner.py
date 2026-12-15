"""Rental engine: handover -> car with renter (live trip to a destination) -> return.

Each rental runs on its own LangGraph thread (CAR-01:rental-001, CAR-01:rental-002, ...).
While the car is out, GPS pings arrive one by one (one every TICK_SECONDS). Each ping is
turned into events and sent to the rental graph as it happens, so alerts appear live.
Owner decisions (interrupt) pause the rental until answer() is called.
"""
from datetime import datetime, timedelta

from langgraph.types import Command

from config import CARS, DESTINATIONS, HOME_BASE, STEP_MINUTES, BEHAVIOURS, thread_config
from memory import store, seed_cars, get_car
from simulator import simulate_route
from events import EventDetector
from graph import rental_graph
from tools.geo import haversine_km

TICK_SECONDS = 3        # real seconds between two GPS pings on screen
seed_cars()
RENTALS = []            # every rental run in this app, oldest first


def destination_distance_km(dest_key):
    d = DESTINATIONS[dest_key]
    return haversine_km(*HOME_BASE, d["lat"], d["lon"])


class CarRun:
    def __init__(self, car_id, renter, destination, behaviour, days):
        self.car_id = car_id
        self.renter = renter
        self.destination = destination          # key in DESTINATIONS
        self.dest_name = DESTINATIONS[destination]["name"]
        self.behaviour = behaviour              # key in BEHAVIOURS
        self.days = days
        number = sum(1 for r in RENTALS if r.car_id == car_id) + 1
        self.rental_id = f"{car_id}:rental-{number:03d}"
        self.cfg = thread_config(self.rental_id)

        car = get_car(store, car_id)
        self.start_fuel = round(car["tank_l"] * 0.9, 1)
        self.start_odo = car["odometer"]

        self.phase = "new"     # new -> handover -> with_renter -> return -> closed
        self.pending = None    # owner question while graph is paused
        self.queue = []        # events still to send to the graph
        self.log = []          # (event, detail) rows for the event log
        self.handed_over_at = None
        self.expected_back = None
        self.returned_at = None
        self.late_hours = 0

        self.pings = []        # full GPS trip, generated at handover
        self.next_ping = 0     # how many pings have been played so far
        self.detector = None
        self.trip_started_at = None

    # ---- Steps in the rental's life ----
    def hand_over(self):
        self.handed_over_at = datetime.now()
        self.expected_back = self.handed_over_at + timedelta(days=self.days)
        self.phase = "handover"
        self.queue = [{"car_id": self.car_id, "event": {
            "type": "handover", "renter_id": self.renter, "days": self.days,
            "expected_return_hour": self.days * 24,
            "fuel_l": self.start_fuel, "odometer_km": self.start_odo}}]
        self._run_queue()

    def advance(self):
        """Called on every screen refresh: play the GPS pings that are due by now."""
        if self.phase != "with_renter" or self.trip_started_at is None:
            return
        elapsed = (datetime.now() - self.trip_started_at).total_seconds()
        self._play_to(min(len(self.pings), int(elapsed // TICK_SECONDS)))

    def start_return(self, late_hours):
        """Car is brought back. Any pings not yet played are played at once."""
        self.late_hours = max(0, late_hours)
        self._play_to(len(self.pings))
        last = self.pings[-1]
        return_event = {"type": "return", "hour": self.days * 24 + self.late_hours,
                        "fuel_l": last["fuel_l"], "odometer_km": last["odometer_km"]}
        self.queue = [{"event": return_event}]
        self.phase = "return"
        self._run_queue()

    def answer(self, ans):
        """Owner ka jawab de kar graph resume karo, phir baaki steps chalao."""
        self.log.append(("owner", str(ans)))
        self._set_pending(rental_graph.invoke(Command(resume=ans), self.cfg))
        self._run_queue()

    # ---- Internals ----
    def _play_to(self, target):
        while self.next_ping < target and self.pending is None and self.phase == "with_renter":
            ping = self.pings[self.next_ping]
            self.next_ping += 1
            for ev in self.detector.check(ping):
                self.queue = [{"event": ev}]
                self._run_queue()

    def _prepare_trip(self):
        state = self.state()
        dest = DESTINATIONS[self.destination]
        self.pings = simulate_route(self.car_id, dest["lat"], dest["lon"],
                                    behaviour=self.behaviour,
                                    start_fuel=state["fuel_start"],
                                    start_odo=state["odo_start"], seed=7)
        self.detector = EventDetector()
        self.next_ping = 0
        self.trip_started_at = datetime.now()

    def _run_queue(self):
        while self.queue and self.pending is None:
            item = self.queue.pop(0)
            ev = item["event"]
            detail = f"ping {ev['t']}" if "t" in ev else ""
            self.log.append((ev["type"], detail))
            self._set_pending(rental_graph.invoke(item, self.cfg))
        self._update_phase()

    def _set_pending(self, result):
        self.pending = result["__interrupt__"][0].value if "__interrupt__" in result else None

    def _update_phase(self):
        if self.pending is not None:
            return
        if self.phase == "handover":
            self.phase = "with_renter"
            self._prepare_trip()
        elif self.phase == "return" and not self.queue:
            self.phase = "closed"
            self.returned_at = datetime.now()

    # ---- Read-only info for the UI ----
    @property
    def status(self):
        if self.pending is not None:
            return "Waiting for owner"
        return {"new": "Preparing", "handover": "Handing over", "with_renter": "With renter",
                "return": "Returning", "closed": "Returned"}[self.phase]

    @property
    def live_label(self):
        """Where the car is and where it is going, shown to the owner."""
        if self.phase != "with_renter":
            return self.status
        if self.next_ping == 0:
            return f"Leaving base for {self.dest_name}"
        if self.next_ping >= len(self.pings):
            return "Back at base, waiting for return"
        leg = self.pings[self.next_ping - 1]["leg"]
        if leg == "out":
            return f"Traveling to {self.dest_name}"
        if leg == "stay":
            return f"Parked at {self.dest_name}"
        return f"Coming back from {self.dest_name}"

    @property
    def current_ping(self):
        return self.pings[self.next_ping - 1] if self.next_ping else None

    @property
    def trail(self):
        return [(p["lat"], p["lon"]) for p in self.pings[:self.next_ping]]

    @property
    def trip_progress(self):
        return self.next_ping / len(self.pings) if self.pings else 0

    @property
    def trip_minutes(self):
        return self.next_ping * STEP_MINUTES

    @property
    def trip_total_minutes(self):
        return len(self.pings) * STEP_MINUTES

    def state(self):
        return rental_graph.get_state(self.cfg).values


# ---- Fleet helpers ----
def active_rental(car_id):
    for run in reversed(RENTALS):
        if run.car_id == car_id and run.phase != "closed":
            return run
    return None


def last_rental(car_id):
    for run in reversed(RENTALS):
        if run.car_id == car_id:
            return run
    return None


def create_rental(car_id, renter, destination, behaviour, days):
    run = CarRun(car_id, renter, destination, behaviour, days)
    RENTALS.append(run)
    run.hand_over()
    return run


def car_ids():
    return list(CARS)
