"""Module 2a: fake GPS + fuel tracker."""
import random

from config import CARS, HOME_BASE, STEP_MINUTES
from tools.geo import haversine_km


def simulate_trip(car_id, scenario="city", steps=24, start_fuel=30.0,
                  start_odo=0.0, seed=None):
    """Har step par ek ping (dict) deta hai.

    scenario: 'city'       -> shehar mein ghoom kar wapas
              'highway'    -> seedha north, over-speed + geofence se bahar
              'fuel_theft' -> city, lekin khari gaari se fuel gayab
    Used by the terminal demo (main.py).
    """
    rng = random.Random(seed)
    car = CARS[car_id]
    lat, lon = HOME_BASE
    fuel, odo = start_fuel, start_odo

    for t in range(1, steps + 1):
        engine_on = True
        if scenario == "highway":
            speed = rng.uniform(80, 110)
            if t == 10:
                speed = 135                   # over-speed moment
            direction = 1                     # seedha north
        else:
            speed = rng.uniform(30, 50)
            direction = 1 if t <= steps // 2 else -1  # jao aur wapas aao

        if scenario == "fuel_theft" and t == steps // 2:
            speed, engine_on = 0.0, False     # gaari khari hai...
            fuel -= 8.0                       # ...lekin 8 litre gayab

        km = speed * STEP_MINUTES / 60
        lat += direction * km / 111           # 1 degree latitude ~ 111 km
        odo += km
        fuel = max(0.0, fuel - km / car["km_per_l"])

        yield {"car_id": car_id, "t": t, "lat": round(lat, 5), "lon": round(lon, 5),
               "speed": round(speed, 1), "engine_on": engine_on,
               "fuel_l": round(fuel, 2), "odometer_km": round(odo, 1)}


def simulate_route(car_id, dest_lat, dest_lon, behaviour="normal",
                   start_fuel=30.0, start_odo=0.0, seed=None):
    """Base se destination tak, wahan thori dair ruk kar, wapas base tak GPS pings.

    Each ping has 'leg': 'out' (going), 'stay' (parked at destination) or 'back' (returning).
    Returns a list of pings.
    """
    rng = random.Random(seed)
    car = CARS[car_id]
    pings = []
    state = {"lat": HOME_BASE[0], "lon": HOME_BASE[1], "fuel": start_fuel,
             "odo": start_odo, "t": 0, "midpoint_done": False}

    def record(speed, engine_on, leg):
        state["t"] += 1
        pings.append({"car_id": car_id, "t": state["t"],
                      "lat": round(state["lat"], 5), "lon": round(state["lon"], 5),
                      "speed": round(speed, 1), "engine_on": engine_on,
                      "fuel_l": round(state["fuel"], 2), "odometer_km": round(state["odo"], 1),
                      "leg": leg})

    def run_leg(target_lat, target_lon, leg, allow_overspeed):
        while True:
            remaining = haversine_km(state["lat"], state["lon"], target_lat, target_lon)
            if remaining < 0.05:
                return
            speed = rng.uniform(70, 95)
            if (allow_overspeed and behaviour == "speeding"
                    and not state["midpoint_done"] and remaining < 60):
                speed, state["midpoint_done"] = 135.0, True
            km = min(speed * STEP_MINUTES / 60, remaining)
            frac = km / remaining
            state["lat"] += (target_lat - state["lat"]) * frac
            state["lon"] += (target_lon - state["lon"]) * frac
            state["odo"] += km
            state["fuel"] = max(0.0, state["fuel"] - km / car["km_per_l"])
            record(speed, True, leg)

    run_leg(dest_lat, dest_lon, "out", allow_overspeed=True)

    for i in range(3):                              # parked at destination
        if behaviour == "fuel_theft" and i == 0:
            state["fuel"] = max(0.0, state["fuel"] - 8.0)   # fuel gayab while parked
        record(0.0, False, "stay")

    run_leg(HOME_BASE[0], HOME_BASE[1], "back", allow_overspeed=False)
    return pings
