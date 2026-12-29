"""Module 9: Owner Assistant: LangChain tools + LLM tool-calling loop, with guardrails."""
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import InMemorySaver

from config import RENTAL_THREADS, thread_config
from memory import store, get_renter, get_car, save_car
from graph import rental_graph
from llm import get_llm
from fleet_db import sync_from_store
from mcp_remote import load_mcp_tools
from guardrails import build_guardrails


@tool
def car_status(car_id: str) -> dict:
    """Ek gaari ki current rental ka status: phase, renter, alerts, fuel report, bill, risk.
    car_id jaise 'CAR-01'."""
    if car_id not in RENTAL_THREADS:
        return {"error": f"Unknown car {car_id}. Available: {list(RENTAL_THREADS)}"}
    v = rental_graph.get_state(thread_config(RENTAL_THREADS[car_id])).values
    return {k: v.get(k) for k in ("phase", "renter_id", "alerts", "fuel_report", "bill", "risk")}


@tool
def renter_history(renter_id: str) -> dict:
    """Renter ka long-term record: rentals, late, fuel issues, alerts, risk score.
    renter_id jaise 'R-ALI'."""
    return get_renter(store, renter_id)


@tool
def car_profile(car_id: str) -> dict:
    """Gaari ka profile: model, odometer, average km/l, last service."""
    return get_car(store, car_id)


@tool
def mark_service_done(car_id: str) -> dict:
    """Gaari ki service ho gayi: last_service_km ko current odometer par set karta hai.
    Sensitive action, owner ki approval ke baad hi chalta hai. car_id jaise 'CAR-01'."""
    car = get_car(store, car_id)
    if not car:
        return {"error": f"Unknown car {car_id}"}
    car["last_service_km"] = car["odometer"]
    save_car(store, car_id, car)
    sync_from_store(store)
    return {"car_id": car_id, "last_service_km": car["last_service_km"],
            "odometer": car["odometer"]}


TOOLS = [car_status, renter_history, car_profile, mark_service_done]
SYSTEM = SystemMessage(content=(
    "Tum V-TRAMS ke owner assistant ho. Hamesha tools se data le kar jawab do, "
    "khud se numbers mat banao. Jawab Roman Urdu mein, chhota aur clear."))


def build_assistant(model=None, judge=None, *, use_mcp: bool = True):
    """Owner assistant with the guardrail layers.
    model and judge can be replaced (tests use fake models). judge checks the answers."""
    llm = model if model is not None else get_llm()
    sync_from_store(store)  # so the fleet MCP server sees the current cars and renters
    tools = TOOLS + (load_mcp_tools() if use_mcp else [])
    return create_agent(
        llm,
        tools,
        system_prompt=SYSTEM,
        middleware=build_guardrails(judge if judge is not None else llm),
        checkpointer=InMemorySaver(),
    )
