"""Custom MCP server: read-only access to the local fleet database (fleet.db).

Run on its own with:  python fleet_mcp_server.py
The owner assistant starts it automatically over stdio (see mcp_remote.py).
"""
from mcp.server.fastmcp import FastMCP

from fleet_db import connect, init_db

mcp = FastMCP("vtrams-fleet")


def _rows(sql, params=()):
    conn = connect()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


@mcp.tool()
def list_cars() -> list[dict]:
    """List all cars in the fleet with model, odometer and service details."""
    return _rows("SELECT * FROM cars ORDER BY id")


@mcp.tool()
def get_car(car_id: str) -> dict:
    """Get one car by its ID, for example 'CAR-01'."""
    rows = _rows("SELECT * FROM cars WHERE id = ?", (car_id,))
    return rows[0] if rows else {"error": f"Unknown car {car_id}"}


@mcp.tool()
def cars_due_for_service() -> list[dict]:
    """List cars whose km since the last service has reached the service interval."""
    return _rows(
        "SELECT id, model, odometer, last_service_km, service_every_km, "
        "odometer - last_service_km AS km_since_service "
        "FROM cars WHERE odometer - last_service_km >= service_every_km ORDER BY id")


@mcp.tool()
def list_renters() -> list[dict]:
    """List all renters with their rental count, late count, fuel flags, alerts and risk score."""
    return _rows("SELECT * FROM renters ORDER BY id")


@mcp.tool()
def get_renter(renter_id: str) -> dict:
    """Get one renter's record by ID, for example 'R-ALI'."""
    rows = _rows("SELECT * FROM renters WHERE id = ?", (renter_id,))
    return rows[0] if rows else {"error": f"Unknown renter {renter_id}"}


if __name__ == "__main__":
    init_db()
    mcp.run()  # stdio transport
