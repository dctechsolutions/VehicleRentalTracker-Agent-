"""Module 2b: raw pings -> events. LLM ko sirf events jayenge, raw data nahi."""
from config import SPEED_LIMIT_KMH, FUEL_TOLERANCE_L
from tools.geo import inside_geofence


class EventDetector:
    def __init__(self):
        self.prev = None         # pichli ping
        self.outside = False     # kya gaari pehle se bahar hai?

    def check(self, ping: dict) -> list[dict]:
        events = []
        if ping["speed"] > SPEED_LIMIT_KMH:
            events.append({"type": "overspeed", **ping})

        out = not inside_geofence(ping["lat"], ping["lon"])
        if out and not self.outside:            # sirf pehli dafa bahar jane par
            events.append({"type": "geofence_breach", **ping})
        self.outside = out

        if self.prev and not ping["engine_on"]:
            drop = self.prev["fuel_l"] - ping["fuel_l"]
            if drop > FUEL_TOLERANCE_L:         # engine band, phir bhi fuel gira
                events.append({"type": "fuel_drop", "drop_l": round(drop, 1), **ping})

        self.prev = ping
        return events
