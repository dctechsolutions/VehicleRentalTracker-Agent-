"""Module 10: poora demo: 3 gaariyan, 3 scenarios, owner approvals, memory, assistant."""
import os

from langgraph.types import Command

from config import RENTAL_THREADS, OWNER_THREAD, thread_config
from memory import store, seed_cars, get_car, get_renter
from simulator import simulate_trip
from events import EventDetector
from graph import rental_graph

AUTO = os.getenv("AUTO_APPROVE") == "1"  # 1 = har sawal ka jawab khud de do


def run(cfg, payload):
    """Graph chalao; interrupt aaye to owner se jawab le kar resume karo."""
    result = rental_graph.invoke(payload, cfg)
    while "__interrupt__" in result:
        ask = result["__interrupt__"][0].value
        print("\n OWNER SE SAWAL:", ask["question"])
        if "bill" in ask:
            print(" Bill:", ask["bill"], "| Fuel:", ask["fuel_report"])
        if AUTO:
            ans = "approve" if "bill" in ask else "yes"
        else:
            ans = input(" Jawab: ").strip() or "yes"
        result = rental_graph.invoke(Command(resume=ans), cfg)
    return result


# (car, renter, scenario, rent days, return hour)  return hour > days*24 = late
DEMO = [
    ("CAR-01", "R-ALI", "city", 2, 47.0),
    ("CAR-02", "R-BILAL", "highway", 1, 27.5),
    ("CAR-03", "R-KASHIF", "fuel_theft", 1, 24.0),
]


def main():
    seed_cars()
    for car_id, renter, scenario, days, return_hour in DEMO:
        print(f"\n=== {car_id} | {renter} | {scenario} ===")
        cfg = thread_config(RENTAL_THREADS[car_id])  # HARD-CODED THREAD
        car = get_car(store, car_id)
        start_fuel = round(car["tank_l"] * 0.9, 1)

        # 1) Handover
        run(cfg, {"car_id": car_id, "event": {
            "type": "handover", "renter_id": renter, "days": days,
            "expected_return_hour": days * 24,
            "fuel_l": start_fuel, "odometer_km": car["odometer"]}})

        # 2) Trip: pings -> events -> agents
        detector, last = EventDetector(), None
        for ping in simulate_trip(car_id, scenario, start_fuel=start_fuel,
                                  start_odo=car["odometer"], seed=7):
            for ev in detector.check(ping):
                run(cfg, {"event": ev})
            last = ping

        # 3) Return
        final = run(cfg, {"event": {"type": "return", "hour": return_hour,
                                    "fuel_l": last["fuel_l"], "odometer_km": last["odometer_km"]}})
        print(" Alerts:", *final.get("alerts", []) or ["(none)"], sep="\n - ")
        print(" Fuel :", final["fuel_report"])
        print(" Bill :", final["bill"])
        print(" Risk :", final["risk"]["summary"])

    # --- Persistence ka saboot ---
    cfg = thread_config(RENTAL_THREADS["CAR-02"])
    snap = rental_graph.get_state(cfg)
    history = list(rental_graph.get_state_history(cfg))
    print(f"\nCAR-02 thread: phase={snap.values['phase']}, checkpoints saved={len(history)}")

    # --- Long-term memory ka saboot ---
    for r in ("R-ALI", "R-BILAL", "R-KASHIF"):
        print(r, get_renter(store, r))

    # --- Owner assistant (LLM key zaroori) ---
    if os.getenv("LLM_MODEL"):
        from assistant import build_assistant
        from langchain.agents.middleware import PIIDetectionError
        bot, ocfg = build_assistant(), thread_config(OWNER_THREAD)
        while (q := input("\nOwner (khali = exit): ").strip()):
            try:
                out = bot.invoke({"messages": [("user", q)]}, ocfg)
                while "__interrupt__" in out:  # sensitive tool: the owner approves or rejects
                    decisions = []
                    for req in out["__interrupt__"][0].value["action_requests"]:
                        print(f"\n Approval chahiye: {req['name']} {req['args']}")
                        ok = AUTO or input(" Approve? (y/n): ").strip().lower() == "y"
                        decisions.append({"type": "approve"} if ok else
                                         {"type": "reject", "message": "Owner ne mana kiya"})
                    out = bot.invoke(Command(resume={"decisions": decisions}), ocfg)
                print("V-TRAMS:", out["messages"][-1].content)
            except PIIDetectionError:
                # Do not print the match: it is the secret the guardrail just caught.
                print("Guardrail: sawal mein API key ya personal data mila, is liye block kiya gaya.")


if __name__ == "__main__":
    main()
