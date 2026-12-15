"""Reports page: rental history, bills, alerts, renter records and car profiles."""
import pandas as pd
import streamlit as st

from memory import store, get_car
from runner import RENTALS, car_ids
from common import fmt, money, show_flash, summary_block

st.title("📊 Reports")
st.caption("History of every rental, bills, alerts and renter records.")
show_flash()

# ---- Summary numbers ----
closed = [r for r in RENTALS if r.phase == "closed"]
billed = sum(r.state().get("bill", {}).get("total", 0) for r in closed)
alerts = sum(len(r.state().get("alerts", [])) for r in RENTALS)
out_now = sum(1 for r in RENTALS if r.phase == "with_renter")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Rentals", len(RENTALS))
k2.metric("Cars out now", out_now)
k3.metric("Total billed", money(billed))
k4.metric("Alerts raised", alerts)

st.divider()

# ---- Rental history with filter ----
st.subheader("Rental history")
choice = st.selectbox("Show rentals for", ["All cars"] + car_ids(), key="report_car")
shown = [r for r in reversed(RENTALS) if choice == "All cars" or r.car_id == choice]

if shown:
    rows = []
    for r in shown:
        vals = r.state()
        rows.append({
            "Rental": r.rental_id,
            "Renter": r.renter,
            "Status": r.status,
            "Handed over": fmt(r.handed_over_at),
            "Returned": fmt(r.returned_at),
            "Late (h)": r.late_hours,
            "Bill (Rs)": vals.get("bill", {}).get("total", "—"),
            "Alerts": len(vals.get("alerts", [])),
            "Risk score": vals.get("risk", {}).get("score", "—"),
        })
    table = pd.DataFrame(rows)
    st.dataframe(table, hide_index=True, width="stretch")
    st.download_button("⬇️ Download as CSV", table.to_csv(index=False).encode("utf-8"),
                       file_name="vtrams_rental_history.csv", mime="text/csv")
else:
    st.info("No rentals for this car yet.")

# ---- Details of one rental ----
if RENTALS:
    st.subheader("Rental details")
    ids = [r.rental_id for r in reversed(RENTALS)]
    picked = st.selectbox("Choose a rental", ids, key="report_rental")
    run = next(r for r in RENTALS if r.rental_id == picked)
    with st.container(border=True):
        st.markdown(f"**{run.rental_id}** · renter **{run.renter}** · {run.status}")
        summary_block(run)

st.divider()

# ---- Renter records ----
st.subheader("Renter records")
renters = [{"Renter": i.key, **i.value} for i in store.search(("renters",))]
if renters:
    st.dataframe(pd.DataFrame(renters), hide_index=True, width="stretch")
else:
    st.info("No renter records yet. A record is created when a car is returned.")

# ---- Car profiles ----
st.subheader("Cars")
cars = []
for car_id in car_ids():
    car = get_car(store, car_id)
    cars.append({
        "Car": car_id,
        "Model": car["model"],
        "Odometer (km)": f"{car['odometer']:,}",
        "Average (km/l)": car["km_per_l"],
        "Last service (km)": f"{car['last_service_km']:,}",
        "Service every (km)": f"{car['service_every_km']:,}",
    })
st.dataframe(pd.DataFrame(cars), hide_index=True, width="stretch")
