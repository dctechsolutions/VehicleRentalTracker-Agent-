"""Module 7-8: workflow graph + in-memory persistence."""
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from state import RentalState
from memory import store
import agents as A


def route_event(state) -> str:
    t, phase = state["event"]["type"], state.get("phase")
    if t in ("handover", "return"):
        return "rental_agent"
    if phase != "active":
        return END                      # rental shuru hi nahi hui: event ignore
    if t in ("overspeed", "geofence_breach"):
        return "monitoring_agent"
    if t == "fuel_drop":
        return "fuel_agent"
    return END


def after_rental(state) -> str:
    return "fuel_agent" if state["phase"] == "returned" else END


def after_fuel(state) -> str:
    return "billing_agent" if state["event"]["type"] == "return" else END


def needs_approval(state) -> str:
    risky = state["fuel_report"]["suspicious"] or state["late_hours"] > 0 or state.get("alerts")
    return "owner_approval" if risky else "risk_agent"


def build_rental_graph():
    g = StateGraph(RentalState)
    for name in ["supervisor", "rental_agent", "monitoring_agent", "fuel_agent",
                 "billing_agent", "owner_approval", "risk_agent", "maintenance_agent"]:
        g.add_node(name, getattr(A, name))

    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", route_event,
                            ["rental_agent", "monitoring_agent", "fuel_agent", END])
    g.add_conditional_edges("rental_agent", after_rental, ["fuel_agent", END])
    g.add_edge("monitoring_agent", END)
    g.add_conditional_edges("fuel_agent", after_fuel, ["billing_agent", END])
    g.add_conditional_edges("billing_agent", needs_approval, ["owner_approval", "risk_agent"])
    g.add_edge("owner_approval", "risk_agent")
    g.add_edge("risk_agent", "maintenance_agent")
    g.add_edge("maintenance_agent", END)

    # PERSISTENCE: checkpointer (thread state) + store (long-term memory)
    return g.compile(checkpointer=InMemorySaver(), store=store)


rental_graph = build_rental_graph()

if __name__ == "__main__":
    print(rental_graph.get_graph().draw_mermaid())  # report ke liye diagram
