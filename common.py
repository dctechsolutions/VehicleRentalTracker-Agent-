"""Helpers shared by the Rent, Track and Reports pages."""
import json
from datetime import datetime

import pandas as pd
import streamlit as st
from streamlit.components.v1 import html as embed_html

from config import DESTINATIONS, BEHAVIOURS, HOME_BASE
from memory import store, get_car
from runner import active_rental, last_rental, create_rental, destination_distance_km
from runner import TICK_SECONDS
from tools.geo import haversine_km

DEST_LABELS = {
    key: f"{d['name']} · about {destination_distance_km(key):.0f} km away"
    for key, d in DESTINATIONS.items()
}


def fmt(t):
    return t.strftime("%d %b %Y, %H:%M") if t else "—"


def money(n):
    return f"Rs {n:,}" if isinstance(n, (int, float)) else "—"


def status_text(run):
    if run is None:
        return "🟢 Available"
    if run.pending is not None:
        return "🟠 Waiting for owner"
    if run.phase == "with_renter":
        return f"🔵 {run.live_label}"
    return {"new": "⚪ Preparing", "handover": "⚪ Handing over",
            "return": "🟣 Returning", "closed": "🟢 Available"}[run.phase]


def flash(kind, text):
    st.session_state.setdefault("messages", []).append((kind, text))


def show_flash():
    for kind, text in st.session_state.pop("messages", []):
        getattr(st, kind)(text)


# ---- Button actions ----
def do_handover(car_id):
    renter = st.session_state[f"renter_{car_id}"].strip().upper()
    if not renter:
        flash("error", "Enter the renter's ID before handing over the car.")
        return
    create_rental(car_id, renter, st.session_state[f"dest_{car_id}"], "normal",
                  int(st.session_state[f"days_{car_id}"]))
    flash("success", f"{car_id} handed over to {renter}.")


def do_return(car_id):
    late = int(st.session_state[f"late_{car_id}"])
    active_rental(car_id).start_return(late)
    flash("success", f"{car_id} returned.")


def do_answer(car_id, answer):
    active_rental(car_id).answer(answer)


def do_typed_answer(car_id):
    active_rental(car_id).answer(st.session_state[f"input_{car_id}"].strip() or "yes")


# ---- Reusable pieces ----
def owner_decision_box(run):
    ask = run.pending
    with st.container(border=True):
        st.markdown("#### ⚠️ Owner decision needed")
        st.write(ask["question"])
        if "bill" in ask:
            c1, c2 = st.columns(2)
            c1.button("✅ Approve bill", key=f"approve_{run.car_id}", type="primary",
                      width="stretch", on_click=do_answer, args=(run.car_id, "approve"))
            c2.button("➖ Remove late fee", key=f"waive_{run.car_id}",
                      width="stretch", on_click=do_answer, args=(run.car_id, "waive_late"))
        else:
            st.text_input("Your answer", value="yes", key=f"input_{run.car_id}",
                          help="Type 'yes' if the fuel is correct, or the correct litres, e.g. 30.5")
            st.button("✅ Send answer", key=f"send_{run.car_id}", type="primary",
                      on_click=do_typed_answer, args=(run.car_id,))


def summary_block(run):
    vals = run.state()
    bill, fuel, risk = vals.get("bill", {}), vals.get("fuel_report", {}), vals.get("risk", {})
    alerts = vals.get("alerts", [])

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total bill", money(bill.get("total")))
    m2.metric("Alerts", len(alerts))
    m3.metric("Fuel gap", f"{fuel.get('gap_l', 0)} L")
    m4.metric("Risk score", f"{risk.get('score', 0)} / 100")

    st.markdown("**Alerts**")
    for alert in alerts or ["No alerts during this rental."]:
        st.write(f"- {alert}")
    st.markdown("**Bill**")
    st.dataframe(pd.DataFrame(list(bill.items()), columns=["Item", "Rs"]),
                 hide_index=True, width="stretch")
    st.markdown("**Renter summary**")
    st.write(risk.get("summary", ""))
    st.markdown("**Event log**")
    st.dataframe(pd.DataFrame(run.log, columns=["Event", "Detail"]),
                 hide_index=True, width="stretch")


def car_header(car_id, right_text=""):
    car = get_car(store, car_id)
    left, right = st.columns([3, 2])
    left.markdown(f"### {car_id} · {car['model']}")
    right.markdown(f"<div style='text-align:right; font-weight:600'>{right_text}</div>",
                   unsafe_allow_html=True)
    return car


def car_metrics(car):
    service_left = car["service_every_km"] - (car["odometer"] - car["last_service_km"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Odometer", f"{car['odometer']:,} km")
    c2.metric("Average", f"{car['km_per_l']} km/l")
    c3.metric("Service due in", f"{service_left:,} km")


MAP_TEMPLATE = """
<!DOCTYPE html>
<html><head>
<meta charset="utf-8" />
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body { margin: 0; height: 100%; font-family: "Segoe UI", sans-serif; }
  #map { height: 100%; width: 100%; border-radius: 12px; }
  .banner { position: absolute; top: 10px; left: 50px; z-index: 999; background: #fff;
            padding: 8px 14px; border-radius: 999px; box-shadow: 0 2px 8px rgba(0,0,0,.15);
            font-weight: 600; color: #1F2937; font-size: 14px; }
  .car-wrap { position: relative; width: 40px; height: 40px; }
  .car-emoji { position: absolute; left: 0; top: 0; font-size: 28px; line-height: 40px;
               text-align: center; width: 40px; animation: bob 0.9s ease-in-out infinite alternate; }
  .ring { position: absolute; left: 4px; top: 4px; width: 32px; height: 32px; border-radius: 50%;
          background: rgba(99,102,241,.35); animation: pulse 1.6s ease-out infinite; }
  @keyframes bob { from { transform: translateY(0); } to { transform: translateY(-4px); } }
  @keyframes pulse { 0% { transform: scale(.6); opacity: 1; } 100% { transform: scale(2.2); opacity: 0; } }
</style>
</head>
<body>
<div style="position:relative; height:100%;">
  <div class="banner" id="banner"></div>
  <div id="map"></div>
</div>
<script>
const d = __DATA__;
document.getElementById("banner").textContent = d.label;

const map = L.map("map", { zoomControl: true });
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap"
}).addTo(map);

// Route so far (dashed)
L.polyline(d.trail, { color: "#6366F1", weight: 4, opacity: 0.7, dashArray: "6 8" }).addTo(map);

// Base and destination
L.circleMarker(d.home, { radius: 9, color: "#10B981", fillColor: "#10B981", fillOpacity: 1 })
  .bindTooltip("Base").addTo(map);
L.circleMarker(d.dest, { radius: 9, color: "#F59E0B", fillColor: "#F59E0B", fillOpacity: 1 })
  .bindTooltip(d.destName).addTo(map);

// Moving car with a pulsing ring
const carIcon = L.divIcon({
  className: "",
  html: '<div class="car-wrap"><div class="ring"></div><div class="car-emoji">🚗</div></div>',
  iconSize: [40, 40], iconAnchor: [20, 20]
});
const marker = L.marker(d.prev, { icon: carIcon }).addTo(map);

// Slide the car from its previous GPS point to the current one
const startAt = performance.now();
const duration = d.slideMs;
function slide(now) {
  const k = Math.min(1, (now - startAt) / duration);
  const e = 1 - Math.pow(1 - k, 3);
  marker.setLatLng([
    d.prev[0] + (d.car[0] - d.prev[0]) * e,
    d.prev[1] + (d.car[1] - d.prev[1]) * e
  ]);
  if (k < 1) requestAnimationFrame(slide);
}
requestAnimationFrame(slide);

map.fitBounds(L.latLngBounds([d.home, d.dest, d.car]).pad(0.25));
</script>
</body></html>
"""


def route_map(run, ping):
    trail = run.trail
    prev = trail[-2] if len(trail) > 1 else trail[-1]
    dest = DESTINATIONS[run.destination]
    data = {
        "home": list(HOME_BASE),
        "dest": [dest["lat"], dest["lon"]],
        "destName": run.dest_name,
        "trail": [list(p) for p in trail],
        "car": [ping["lat"], ping["lon"]],
        "prev": list(prev),
        "label": f"{run.car_id} · {run.live_label}",
        "slideMs": max(300, TICK_SECONDS * 1000 - 500),
    }
    embed_html(MAP_TEMPLATE.replace("__DATA__", json.dumps(data)), height=380)


@st.fragment(run_every=2)
def live_panel(car_id):
    """Refreshes every 2 seconds on its own."""
    run = active_rental(car_id)
    if run is None or run.phase != "with_renter":
        return
    run.advance()
    ping = run.current_ping

    st.markdown(f"**{run.live_label}** · last GPS update {datetime.now():%H:%M:%S}")
    if ping is None:
        st.info("Waiting for the first GPS ping…")
        return

    st.progress(run.trip_progress,
                text=f"Trip time {run.trip_minutes} of {run.trip_total_minutes} min")
    route_map(run, ping)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Speed", f"{ping['speed']:.0f} km/h")
    m2.metric("Distance from base", f"{haversine_km(ping['lat'], ping['lon'], *HOME_BASE):.1f} km")
    m3.metric("Fuel left", f"{ping['fuel_l']:.1f} L")
    m4.metric("Engine", "On" if ping["engine_on"] else "Off")

    alerts = run.state().get("alerts", [])
    if alerts:
        st.warning(f"{len(alerts)} alert(s) so far")
        for alert in alerts:
            st.write(f"- {alert}")


def last_returned_text(car_id):
    last = last_rental(car_id)
    if last and last.returned_at:
        return fmt(last.returned_at)
    return "—"
