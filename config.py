"""Module 1: saari settings ek jagah + hard-coded threads."""
APP_NAME = "V-TRAMS"

# --- Simulation ---
STEP_MINUTES = 5                  # har GPS ping 5 minute baad
HOME_BASE = (32.1617, 74.1883)    # Gujranwala (approx)
GEOFENCE_RADIUS_KM = 60           # is daire se bahar = alert
SPEED_LIMIT_KMH = 120

# --- Destinations renters can choose (dashboard) ---
DESTINATIONS = {
    "LAHORE": {"name": "Lahore", "lat": 31.5204, "lon": 74.3587},
    "FAISALABAD": {"name": "Faisalabad", "lat": 31.4504, "lon": 73.1350},
    "ISLAMABAD": {"name": "Islamabad", "lat": 33.6844, "lon": 73.0479},
    "SIALKOT": {"name": "Sialkot", "lat": 32.4945, "lon": 74.5229},
}

# --- Driving behaviour (used to test alerts and fuel checks) ---
BEHAVIOURS = {
    "normal": "Normal drive",
    "speeding": "Speeding on the way",
    "fuel_theft": "Fuel stolen while parked",
}

# --- Rates (example values, owner apni marzi se badle) ---
RATES = {
    "per_day": 6000,          # Rs per din
    "free_km_per_day": 200,   # itne km free
    "per_extra_km": 20,       # Rs per extra km
    "late_per_hour": 500,     # Rs per late ghanta
}
FUEL_PRICE_PER_L = 265        # Rs per litre (example)
FUEL_TOLERANCE_L = 2.0        # itna farq normal maana jayega

# --- Fleet (starting profiles; Module 5 inhein memory mein daalta hai) ---
CARS = {
    "CAR-01": {"model": "Suzuki Cultus", "tank_l": 35, "km_per_l": 14,
               "odometer": 42000, "last_service_km": 40000,
               "service_every_km": 5000},
    "CAR-02": {"model": "Toyota Corolla", "tank_l": 50, "km_per_l": 11,
               "odometer": 88000, "last_service_km": 83100,
               "service_every_km": 5000},
    "CAR-03": {"model": "Honda City", "tank_l": 40, "km_per_l": 12,
               "odometer": 61000, "last_service_km": 60000,
               "service_every_km": 5000},
}

# --- HARD-CODED THREADS ---
# Har gaari ki current rental ka fixed thread_id. Ek thread = ek rental ki poori kahani.
RENTAL_THREADS = {
    "CAR-01": "CAR-01:rental-001",
    "CAR-02": "CAR-02:rental-001",
    "CAR-03": "CAR-03:rental-001",
}
OWNER_THREAD = "owner:assistant"  # owner ki chat ka apna thread


def thread_config(thread_id: str) -> dict:
    """LangGraph ko thread batane ka standard tareeqa."""
    return {"configurable": {"thread_id": thread_id}}
