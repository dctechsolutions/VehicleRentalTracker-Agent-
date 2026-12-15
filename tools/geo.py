"""Module 3: deterministic geo tools (LLM nahi, sirf Python math)."""
from math import radians, sin, cos, asin, sqrt

from config import HOME_BASE, GEOFENCE_RADIUS_KM


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    """Do GPS points ke darmiyan seedha faasla (km)."""
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(a))


def inside_geofence(lat, lon, center=HOME_BASE, radius_km=GEOFENCE_RADIUS_KM) -> bool:
    return haversine_km(lat, lon, *center) <= radius_km
