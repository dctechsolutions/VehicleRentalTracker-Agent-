import importlib

import pytest

import config


def reload_with(monkeypatch, **env):
    for key in ("MCP_REMOTE_URL", "MCP_REMOTE_TRANSPORT", "MCP_REMOTE_TOKEN", "MCP_REMOTE_TIMEOUT"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return importlib.reload(config)


def test_disabled_when_no_url(monkeypatch):
    cfg = reload_with(monkeypatch)
    assert cfg.mcp_remote_config() is None


def test_url_without_token(monkeypatch):
    cfg = reload_with(monkeypatch, MCP_REMOTE_URL="https://example.com/mcp")
    assert cfg.mcp_remote_config() == {
        "vtrams_remote": {"transport": "streamable_http", "url": "https://example.com/mcp", "timeout": 10.0}
    }


def test_token_adds_bearer_header(monkeypatch):
    cfg = reload_with(monkeypatch, MCP_REMOTE_URL="https://example.com/mcp",
                      MCP_REMOTE_TOKEN="abc", MCP_REMOTE_TRANSPORT="sse")
    conn = cfg.mcp_remote_config()["vtrams_remote"]
    assert conn["transport"] == "sse"
    assert conn["headers"] == {"Authorization": "Bearer abc"}


def test_bad_transport_rejected(monkeypatch):
    cfg = reload_with(monkeypatch, MCP_REMOTE_URL="https://example.com/mcp", MCP_REMOTE_TRANSPORT="stdio")
    with pytest.raises(ValueError):
        cfg.mcp_remote_config()


def test_non_http_url_rejected(monkeypatch):
    cfg = reload_with(monkeypatch, MCP_REMOTE_URL="ftp://example.com/mcp")
    with pytest.raises(ValueError):
        cfg.mcp_remote_config()


def teardown_module(module):
    importlib.reload(config)


FLEET_TOOLS = {"list_cars", "get_car", "cars_due_for_service", "list_renters", "get_renter"}


def test_servers_without_remote_url_has_fleet_and_weather(monkeypatch):
    cfg = reload_with(monkeypatch)
    assert list(cfg.mcp_servers_config()) == ["fleet_db", "weather"]


def test_weather_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("MCP_WEATHER_ENABLED", "0")
    cfg = reload_with(monkeypatch)
    assert list(cfg.mcp_servers_config()) == ["fleet_db"]


def test_loader_loads_fleet_tools_when_remote_unreachable(monkeypatch):
    monkeypatch.setenv("MCP_WEATHER_ENABLED", "0")
    reload_with(monkeypatch, MCP_REMOTE_URL="http://127.0.0.1:9/mcp")
    import mcp_remote
    importlib.reload(mcp_remote)
    names = {t.name for t in mcp_remote.load_mcp_tools()}
    assert names == FLEET_TOOLS  # remote is down, custom fleet server still works


def test_fleet_tools_run_against_local_database(monkeypatch):
    reload_with(monkeypatch)
    import fleet_db
    fleet_db.init_db()
    import mcp_remote
    importlib.reload(mcp_remote)
    tools = {t.name: t for t in mcp_remote.load_mcp_tools()}
    assert FLEET_TOOLS <= set(tools)
    car = tools["get_car"].invoke({"car_id": "CAR-02"})
    assert "Toyota Corolla" in str(car)
