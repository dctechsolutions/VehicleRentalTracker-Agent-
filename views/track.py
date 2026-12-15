"""Track page: live position of every car that is with a renter."""
import streamlit as st

from runner import active_rental, car_ids
from common import show_flash, car_header, status_text, live_panel

st.title("📍 Live tracking")
st.caption("Cars currently with a renter. The map refreshes every 2 seconds.")
show_flash()

out_now = []
for car_id in car_ids():
    run = active_rental(car_id)
    if run is not None and run.phase == "with_renter":
        out_now.append(run)

if not out_now:
    st.info("No car is with a renter right now.")
    st.page_link("views/rent.py", label="Go to Rent to hand over a car", icon="🔑")
else:
    for run in out_now:
        with st.container(border=True):
            car_header(run.car_id, status_text(run))
            st.markdown(f"Renter: **{run.renter}**")
            live_panel(run.car_id)
            st.page_link("views/rent.py", label="Return this car on the Rent page", icon="↩️")
