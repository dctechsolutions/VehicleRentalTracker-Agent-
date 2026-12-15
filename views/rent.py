"""Rent page: hand cars over, answer owner decisions, and record returns."""
import streamlit as st

from runner import active_rental, last_rental, car_ids
from common import (DEST_LABELS, fmt, show_flash, status_text, do_handover, do_return,
                    owner_decision_box, summary_block, car_header, car_metrics)

st.title("🔑 Rent a car")
st.caption("Hand a car to a renter, answer owner decisions, and record returns.")
show_flash()

for car_id in car_ids():
    run = active_rental(car_id)
    last = last_rental(car_id)
    with st.container(border=True):
        car = car_header(car_id, status_text(run))
        car_metrics(car)

        if run is None:
            with st.form(f"handover_form_{car_id}", border=False):
                st.markdown("#### Hand over this car")
                r1, r2 = st.columns([2, 1])
                r1.text_input("Renter ID", key=f"renter_{car_id}", placeholder="e.g. R-ALI",
                              help="The renter's ID. It is saved to their record.")
                r2.number_input("Days", min_value=1, max_value=30, value=1, step=1,
                                key=f"days_{car_id}")
                st.selectbox("Where is the renter going?", list(DEST_LABELS),
                             format_func=DEST_LABELS.get, key=f"dest_{car_id}")
                st.form_submit_button("🔑 Hand over car", type="primary", width="stretch",
                                      on_click=do_handover, args=(car_id,))
            if last:
                with st.expander(f"Last rental: {last.renter} · returned {fmt(last.returned_at)}"):
                    summary_block(last)

        elif run.pending is not None:
            owner_decision_box(run)

        elif run.phase == "with_renter":
            st.info(f"**{run.renter}** has the car and is going to **{run.dest_name}**. "
                    f"Handed over {fmt(run.handed_over_at)} · expected back {fmt(run.expected_back)}")
            st.page_link("views/track.py", label="📍 Track live on the map", icon="📍",
                         width="stretch")
            with st.form(f"return_form_{car_id}", border=False):
                c1, c2 = st.columns([1, 3])
                c1.number_input("Hours late", min_value=0, max_value=72, value=0, step=1,
                                key=f"late_{car_id}")
                c2.caption("If the trip is still running, the rest of it is played at once.")
                st.form_submit_button("↩️ Return car", type="primary", width="stretch",
                                      on_click=do_return, args=(car_id,))
        else:
            st.info("Working on it…")
