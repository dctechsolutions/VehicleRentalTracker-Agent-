"""Module 1: saari settings ek jagah + hard-coded threads."""
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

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

# --- Remote MCP server (optional) ---
# Set these in .env to let the app use tools from a remote MCP server.
# Leave MCP_REMOTE_URL empty to turn it off (the default).
MCP_REMOTE_NAME = "vtrams_remote"
MCP_REMOTE_URL = os.getenv("MCP_REMOTE_URL", "").strip()
MCP_REMOTE_TRANSPORT = os.getenv("MCP_REMOTE_TRANSPORT", "streamable_http").strip()  # or "sse"
MCP_REMOTE_TOKEN = os.getenv("MCP_REMOTE_TOKEN", "").strip()   # sent as Bearer token, optional
MCP_REMOTE_TIMEOUT = float(os.getenv("MCP_REMOTE_TIMEOUT", "10"))  # seconds
MCP_REMOTE_TRANSPORTS = ("streamable_http", "sse")


def mcp_remote_config() -> dict | None:
    """Connection dict for a remote MCP server, in the format
    langchain-mcp-adapters' MultiServerMCPClient takes.
    Returns None when MCP_REMOTE_URL is not set."""
    if not MCP_REMOTE_URL:
        return None
    if MCP_REMOTE_TRANSPORT not in MCP_REMOTE_TRANSPORTS:
        raise ValueError(
            f"MCP_REMOTE_TRANSPORT must be one of {MCP_REMOTE_TRANSPORTS}, "
            f"got {MCP_REMOTE_TRANSPORT!r}")
    if not MCP_REMOTE_URL.startswith(("http://", "https://")):
        raise ValueError(f"MCP_REMOTE_URL must start with http:// or https://, got {MCP_REMOTE_URL!r}")

    conn = {
        "transport": MCP_REMOTE_TRANSPORT,
        "url": MCP_REMOTE_URL,
        "timeout": MCP_REMOTE_TIMEOUT,
    }
    if MCP_REMOTE_TOKEN:
        conn["headers"] = {"Authorization": f"Bearer {MCP_REMOTE_TOKEN}"}
    return {MCP_REMOTE_NAME: conn}


MCP_WEATHER_ENABLED = os.getenv("MCP_WEATHER_ENABLED", "1") == "1"
# Only these tools from each server go to the LLM. The weather server has 19 tools,
# and sending all of them exceeds the Groq per-minute token limit.
MCP_TOOL_ALLOWLIST = {
    "weather": {"geocoding", "weather_forecast"},
}


def mcp_servers_config() -> dict:
    """Every MCP server the owner assistant loads, in the format MultiServerMCPClient takes.
    Custom server: the local fleet database (fleet_mcp_server.py), always on.
    External server: Open-Meteo weather (npm open-meteo-mcp-server, no API key), on by default.
    Remote server: only when MCP_REMOTE_URL is set."""
    servers = {
        "fleet_db": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(Path(__file__).with_name("fleet_mcp_server.py"))],
        },
    }
    if MCP_WEATHER_ENABLED:
        servers["weather"] = {
            "transport": "stdio",
            "command": shutil.which("npx") or "npx",
            "args": ["-y", "open-meteo-mcp-server"],
        }
    remote = mcp_remote_config()
    if remote:
        servers.update(remote)
    return servers


def thread_config(thread_id: str) -> dict:
    """LangGraph ko thread batane ka standard tareeqa."""
    return {"configurable": {"thread_id": thread_id}}
