"""Module 6: har agent ek node hai. Hisaab tools karte hain, faislay agents."""
from langgraph.config import get_store
from langgraph.types import interrupt

from config import SPEED_LIMIT_KMH
from memory import get_car, save_car, get_renter, save_renter, bump_renter
from tools.billing import rental_bill
from tools.fuel import fuel_check
from llm import llm_say


# 0) SUPERVISOR: event note karta hai; route graph.py ka route_event() chunta hai
def supervisor(state):
    return {"last_event_type": state["event"]["type"]}


# 1) RENTAL AGENT: handover aur return
def rental_agent(state):
    ev = state["event"]
    if ev["type"] == "handover":
        answer = interrupt({
            "question": f"{state['car_id']} handover: fuel in tank is {ev['fuel_l']} L, "
                        f"odometer {ev['odometer_km']} km. Is this correct? "
                        f"Type 'yes' or enter the correct litres."})
        fuel = ev["fuel_l"] if str(answer).strip().lower() in ("", "yes", "y") else float(answer)
        return {"phase": "active", "renter_id": ev["renter_id"], "days": ev["days"],
                "expected_return_hour": ev["expected_return_hour"],
                "fuel_start": fuel, "odo_start": ev["odometer_km"]}

    # return event
    late = max(0.0, ev["hour"] - state["expected_return_hour"])
    return {"phase": "returned", "fuel_end": ev["fuel_l"],
            "odo_end": ev["odometer_km"], "late_hours": round(late, 1)}


# 2) MONITORING AGENT: over-speed aur geofence
def monitoring_agent(state):
    ev = state["event"]
    if ev["type"] == "overspeed":
        msg = f"[OVERSPEED] {state['car_id']}: {ev['speed']} km/h (limit {SPEED_LIMIT_KMH}) at ping {ev['t']}"
    else:
        msg = f"[GEOFENCE] {state['car_id']} allowed area se bahar: ({ev['lat']}, {ev['lon']})"
    bump_renter(get_store(), state["renter_id"], "alerts")  # long-term memory update
    return {"alerts": [msg]}


# 3) FUEL AGENT: trip ke dauran chori + return par compare
def fuel_agent(state):
    ev, store = state["event"], get_store()
    if ev["type"] == "fuel_drop":
        bump_renter(store, state["renter_id"], "alerts")
        return {"alerts": [f"[FUEL DROP] {state['car_id']} khari thi (engine off) lekin "
                           f"{ev['drop_l']} L kam hua: chori ka shak"]}
    car = get_car(store, state["car_id"])
    km = state["odo_end"] - state["odo_start"]
    return {"fuel_report": fuel_check(state["fuel_start"], state["fuel_end"], km, car["km_per_l"])}


# 4) BILLING AGENT: bill sirf tool banata hai
def billing_agent(state):
    km = state["odo_end"] - state["odo_start"]
    fuel_missing = state["fuel_start"] - state["fuel_end"]  # utna fuel wapas dalwana hai
    return {"bill": rental_bill(state["days"], km, state["late_hours"], fuel_missing)}


# 5) OWNER APPROVAL: human-in-the-loop
def owner_approval(state):
    decision = interrupt({
        "question": "Approve the bill? Choose 'approve', or 'waive_late' to remove the late fee.",
        "bill": state["bill"], "fuel_report": state["fuel_report"],
        "alerts": state.get("alerts", [])})
    bill = dict(state["bill"])
    if str(decision).strip().lower() == "waive_late":
        bill["total"] -= bill["late_fee"]
        bill["late_fee"] = 0
    return {"bill": bill, "owner_decision": str(decision)}


# 6) RISK AGENT: renter ka record (long-term memory)
def risk_agent(state):
    store = get_store()
    r = get_renter(store, state["renter_id"])
    r["rentals"] += 1
    if state["late_hours"] > 0:
        r["late_count"] += 1
    if state["fuel_report"]["suspicious"]:
        r["fuel_flags"] += 1
    r["risk_score"] = min(100, 15 * r["late_count"] + 25 * r["fuel_flags"] + 5 * r["alerts"])
    save_renter(store, state["renter_id"], r)
    fallback = (f"Risk score {r['risk_score']}/100 ({r['rentals']} rentals, {r['late_count']} late, "
                f"{r['fuel_flags']} fuel issues, {r['alerts']} alerts)")
    summary = llm_say(f"For a rent-a-car owner, in 2 short lines of English: this renter's record is {r}. "
                      "Should the car be rented to them again?", fallback)
    return {"risk": {"score": r["risk_score"], "summary": summary}, "phase": "closed"}


# 7) MAINTENANCE AGENT: odometer, average, service
def maintenance_agent(state):
    store = get_store()
    car = get_car(store, state["car_id"])
    km = state["odo_end"] - state["odo_start"]
    car["odometer"] = round(state["odo_end"], 1)
    rep = state["fuel_report"]
    if not rep["suspicious"] and rep["used_l"] > 0:  # average sirf saaf trip se
        car["km_per_l"] = round(0.8 * car["km_per_l"] + 0.2 * (km / rep["used_l"]), 2)
    save_car(store, state["car_id"], car)

    due_in = car["service_every_km"] - (car["odometer"] - car["last_service_km"])
    if due_in <= 0:
        return {"alerts": [f"[SERVICE] {state['car_id']} ki service due hai ({-due_in:.0f} km upar)"]}
    return {}
