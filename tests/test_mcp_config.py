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
