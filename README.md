# V-TRAMS · Vehicle Tracking & Rental Agent Management System

Rent-a-car tracker built with LangGraph (agents, persistence, human-in-the-loop) and Streamlit (screens).
See `REPORT.md` for the concepts and where each one lives in the code.

## Setup on a new laptop

Requirements: Python 3.10 or newer, and internet access (for the map and the LLM).

1. **Unzip** the folder anywhere (for example `Documents\vtrams`).
2. **Open a terminal in the `vtrams` folder** (File Explorer: click the address bar, type `cmd`, press Enter).
3. **Create the virtual environment:**
   ```
   python -m venv .venv
   .venv\Scripts\activate
   ```
   If PowerShell blocks the activate script, run once:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
4. **Install the packages** (the versions are pinned in `requirements.txt`):
   ```
   python -m pip install -r requirements.txt
   ```
5. **Add your API key** (optional; without it the app still runs, but the LLM summaries and the owner assistant use fallback text):
   - Copy `.env.example` to `.env` in the same folder.
   - Replace `apni_key_yahan` with your Groq key. Do not put quotation marks around it.
   - Keep `LLM_MODEL=groq:openai/gpt-oss-120b`, or use a current model name from the Groq console.
6. **Run the tests** (should show 4 passed):
   ```
   python -m pytest -q .
   ```
7. **Start the app:**
   ```
   streamlit run app.py
   ```
   Open **http://localhost:8501** in your browser. To stop it, press Ctrl+C in the terminal.

## What not to copy between laptops

- **`.venv`**: do not copy it. It only works on the PC where it was made. Create it again with step 3.
- **`.env`**: do not zip it or share it. It holds your private key. Create it again with step 5.
- **`__pycache__`** and **`.pytest_cache`**: safe to delete. They are rebuilt automatically.

If you zip the folder to move it, leave out `.venv` and `.env`.

## Troubleshooting

- **`python` not found:** install Python from python.org and tick "Add python.exe to PATH", or use `py -3` instead of `python`.
- **Port 8501 already in use:** run `streamlit run app.py --server.port 8502`.
- **Map is blank:** the map needs internet access to load its tiles and the Leaflet library.
- **`LLM unavailable` in the summaries:** check the key in `.env`, and check that `LLM_MODEL` is a model listed in the Groq console.
- **State is empty after a restart:** this is expected. All data is kept in memory, so restarting the app clears the rentals.

## Project layout

```
app.py              Entry point: top navigation and styling
views/              The three pages: rent.py, track.py, reports.py
common.py           Shared UI pieces (cards, owner decisions, live map)
runner.py           Rental engine: handover, live trip, return
agents.py           The 8 agent nodes
graph.py            The LangGraph workflow (routing, interrupts, checkpointer)
state.py            Rental state and the alerts reducer
memory.py           Long-term memory (InMemoryStore)
simulator.py        Fake GPS pings for the trips
events.py           Pings to events (overspeed, geofence, fuel drop)
tools/              Deterministic tools: geo.py, billing.py, fuel.py
assistant.py        Owner assistant (LLM tool calling)
llm.py              LLM helper with fallback text
config.py           Settings, rates, cars, destinations, thread IDs
main.py             Terminal demo (no browser needed)
tests/              pytest tests for the tools
.streamlit/config.toml   Theme and hides the Deploy button
```
