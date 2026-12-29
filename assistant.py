"""Module 9: Owner Assistant: LangChain tools + LLM tool-calling loop."""
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import InMemorySaver

from config import RENTAL_THREADS, thread_config
from memory import store, get_renter, get_car
from graph import rental_graph
from llm import get_llm
from fleet_db import sync_from_store
from mcp_remote import load_mcp_tools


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


TOOLS = [car_status, renter_history, car_profile]
SYSTEM = SystemMessage(content=(
    "Tum V-TRAMS ke owner assistant ho. Hamesha tools se data le kar jawab do, "
    "khud se numbers mat banao. Jawab Roman Urdu mein, chhota aur clear."))


def build_assistant():
    sync_from_store(store)  # so the fleet MCP server sees the current cars and renters
    tools = TOOLS + load_mcp_tools()
    llm = get_llm().bind_tools(tools)

    def assistant(state: MessagesState):
        return {"messages": [llm.invoke([SYSTEM] + state["messages"])]}

    g = StateGraph(MessagesState)
    g.add_node("assistant", assistant)
    g.add_node("tools", ToolNode(tools))
    g.add_edge(START, "assistant")
    g.add_conditional_edges("assistant", tools_condition)  # tool call? -> tools, warna END
    g.add_edge("tools", "assistant")                       # result le kar wapas LLM
    return g.compile(checkpointer=InMemorySaver())
