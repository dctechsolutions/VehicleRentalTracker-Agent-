# V-TRAMS: Project Report

**Vehicle Tracking & Rental Agent Management System**

A multi-agent system for a rent-a-car owner with 3 to 20 cars. It follows each car on a live trip, raises alerts for overspeed, leaving the area, and fuel loss, prepares the bill on return, asks the owner to decide on doubtful cases, and keeps a history for every renter.

- **Framework:** LangGraph (agents, state, persistence, human-in-the-loop), LangChain (tools and LLM), Streamlit (screens)
- **Storage:** in memory only, as the course guide specifies. Data lasts for one run of the program.
- **Language:** Python 3.10+. Tested with Python 3.14.

---

## 1. Problem and solution

**Problem.** The owner cannot watch every car on a map. Returns are disputed over fuel, kilometres, late fees and overspeeding.

**Solution.** Plain Python turns raw GPS pings into events (overspeed, geofence breach, fuel drop, return). Agents act on those events. The LLM never sees raw GPS data. It only writes text. Money and fuel figures come from tested Python functions. The owner approves the decisions that matter.

## 2. Architecture

Data flow from the GPS to the agents to the screen:

```mermaid
flowchart LR
    SIM[Simulator<br/>GPS pings] --> EVT[Event detector<br/>plain Python]
    EVT --> G[Rental graph<br/>8 agents]
    G <--> MEM[(Long-term memory<br/>InMemoryStore)]
    G <--> CP[(Thread state<br/>InMemorySaver)]
    G --> UI[Streamlit pages<br/>Rent · Track · Reports]
    UI -->|owner answers| G
    ASK[Owner assistant<br/>LLM + tools] --> MEM
    ASK --> CP
```

**Rental graph.** One graph run per event, on the thread of that car's current rental. The graph is compiled with a checkpointer (thread state) and a store (long-term memory).

```mermaid
flowchart TD
    START([start]) --> SUP[supervisor]
    SUP -->|handover, return| RENT[rental_agent]
    SUP -->|overspeed, geofence| MON[monitoring_agent]
    SUP -->|fuel_drop| FUEL[fuel_agent]
    RENT -->|car returned| FUEL
    FUEL -->|return| BILL[billing_agent]
    BILL -->|late, fuel gap or alerts| OWN{{owner_approval<br/>interrupt}}
    BILL -->|clean| RISK[risk_agent]
    OWN --> RISK
    RISK --> MAINT[maintenance_agent]
    MON --> END([end])
    FUEL --> END
    MAINT --> END
```

## 3. Concepts and where they are in the code

| Course concept | What it does in V-TRAMS | Where in the code |
|---|---|---|
| **Hard-coded threads** | Each car's rental has a fixed thread ID, for example `CAR-01:rental-001`. A second rental on the same car gets `rental-002`, so the first rental's state is kept. | `config.py` (`RENTAL_THREADS`, `thread_config`), `runner.py` (`CarRun`) |
| **Deterministic tools** | Distance, geofence, bill and fuel comparison are plain functions with unit tests. | `tools/geo.py`, `tools/billing.py`, `tools/fuel.py`, `tests/test_tools.py` |
| **State and reducer** | `RentalState` holds one rental's data. `alerts` uses `operator.add`, so alerts from every agent collect instead of overwriting each other. | `state.py` |
| **Long-term memory** | `InMemoryStore` keeps the car profiles and each renter's record across all rentals. | `memory.py` |
| **Multi-agent** | Eight nodes, each with one job (section 4). | `agents.py` |
| **Workflow** | `StateGraph` with conditional edges. The supervisor and the routing functions choose the next agent. | `graph.py` |
| **Persistence** | `InMemorySaver` saves the state after each step. Past checkpoints can be read with `get_state_history`. | `graph.py`, `main.py` (checkpoint count) |
| **Human-in-the-loop** | `interrupt()` pauses the graph for the owner. `Command(resume=...)` continues it from the same point. Used for handover fuel and bill approval. | `agents.py` (`rental_agent`, `owner_approval`), `runner.py` (`answer`) |
| **LangChain tool calling** | The owner assistant uses `@tool` functions, `bind_tools` and `ToolNode`. The LLM chooses the tool and reads the result. | `assistant.py` |
| **Simulation and events** | Trips are generated as GPS pings. The event detector turns pings into events. | `simulator.py` (`simulate_route`, `simulate_trip`), `events.py` |
| **Live processing** | Pings are played one by one on a timer. Each one is sent to the graph as it happens. | `runner.py` (`advance`, `_play_to`) |
| **Config as data** | Rates, fuel price, car profiles, destinations and thresholds are in one file, so the owner can change them without touching the logic. | `config.py` |
| **Optional LLM with fallback** | Renter summaries use the LLM when a key is set. Without a key, a plain-text fallback is used. | `llm.py`, `agents.py` (`risk_agent`) |

## 4. The eight agents

| Agent | Job | Runs when | Type |
|---|---|---|---|
| Supervisor | Records the event type. The routing decision is in `route_event`. | Every event | Code |
| Rental agent | Handover (asks the owner to confirm fuel) and return (late hours). | Handover, return | Code + owner |
| Monitoring agent | Records overspeed and leaving-the-area alerts. Updates the renter's alert count. | Overspeed, geofence breach | Code |
| Fuel agent | Records fuel drops during a trip. At return, compares fuel used with distance driven. | Fuel drop, return | Code |
| Billing agent | Builds the bill: rent, extra km, late fee, fuel refill. | After return | Tool |
| Owner approval | Pauses for the owner when the bill is doubtful. The owner can approve or remove the late fee. | Late, fuel gap, or any alert | Owner (interrupt) |
| Risk agent | Updates the renter record and the risk score (late 15, fuel issue 25, alert 5, maximum 100). Writes a short summary. | Rental close | Code + LLM |
| Maintenance agent | Updates odometer and average km/l (only from clean trips). Raises a service alert when service is due. | Rental close | Code |

**Owner assistant** (separate graph, `assistant.py`): a chat agent that answers questions such as "which car is due for service?" by calling three tools: `car_status`, `renter_history` and `car_profile`.

## 5. Screens (Streamlit)

| Page | For | Main features |
|---|---|---|
| **Rent** | Front desk | Hand over a car (renter ID, days, destination). Answer owner decisions. Return a car with hours late. |
| **Track** | Live monitoring | Cars currently out. Animated map with the route, speed, distance from base, fuel, engine state and alerts. Refreshes every 2 seconds. |
| **Reports** | Owner | Summary numbers, rental history with filter and CSV download, rental details, renter records, car profiles. |

Top navigation bar, large buttons, and one colour scheme are set in `app.py` and `.streamlit/config.toml`. The Deploy button is hidden.

## 6. Rules and numbers

- **Rates** (`config.py`): Rs 6,000 per day, 200 km free per day, Rs 20 per extra km, Rs 500 per late hour, Rs 265 per litre.
- **Fuel check:** the gap between fuel used and fuel expected from distance must be more than 2 litres to be flagged.
- **Speed limit:** 120 km/h. Every GPS reading above the limit raises an overspeed event.
- **Geofence:** 60 km around Gujranwala. Only the first crossing out raises an alert.
- **Average km/l:** updated as 80% old + 20% new, only from clean trips.
- **Service:** every 5,000 km after the last service.

## 7. How it was verified

| Check | Result |
|---|---|
| Unit tests (`pytest`): distance, geofence, bill, fuel check | 4 passed |
| Terminal demo with auto-approve | 3 rentals run to closed; the expected alerts and approvals appear |
| Terminal demo with typed answers (piped input) | Same results |
| Full lifecycle in the engine (handover, trip, return, approval, reuse of car) | Passed |
| Live trip playback to four destinations, with speeding and fuel-theft cases | Expected alerts for each |
| Owner assistant with the LLM | Answered correctly from the car records |
| Streamlit pages (Rent, Track, Reports) under the test runner | No errors |

**Not yet verified:** the look and animation of the map and the buttons in a real browser, and the live refresh behaviour over a long session.

## 8. Limitations

- **Simulated data only.** The GPS trips are generated, not received from a tracker.
- **In memory.** Restarting the program clears every rental and record. The guide lists SQLite persistence as the next step.
- **Shared state.** All browser tabs share one fleet, because the data lives in one running program.
- **Trip timing.** A trip plays one GPS point every 3 seconds, so a trip to Islamabad takes about three minutes.
- **Model.** The Groq model in the guide (`llama-3.3-70b-versatile`) is no longer offered. The project uses `openai/gpt-oss-120b`.

## 9. Possible next steps

- SQLite persistence, so records survive a restart.
- A real tracker feed (for example Traccar) in place of the simulator.
- New scenarios: idle for a long time, tow, and loss of signal.
- Renter login, and per-owner access.
