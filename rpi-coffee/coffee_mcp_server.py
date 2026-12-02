#!/usr/bin/env python3
"""Expose the Raspberry Pi coffee and vacuum Flask API as MCP tools."""

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings


FLASK_API_BASE_URL = "http://127.0.0.1:8090"
MCP_BIND_HOST = "0.0.0.0"
MCP_PORT = 8091
COFFEE_REQUEST_TIMEOUT_SECONDS = 240
VACUUM_REQUEST_TIMEOUT_SECONDS = 120

mcp = MCPServer("rpi-coffee")


def call_flask_api(path: str, timeout_seconds: int) -> str:
    """Call one of the existing Flask endpoints on this Raspberry Pi."""
    request = Request(f"{FLASK_API_BASE_URL}{path}", method="GET")

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            return response.read().decode("utf-8").strip()
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace").strip()
        suffix = f": {details}" if details else ""
        raise RuntimeError(
            f"Raspberry Pi Flask API returned HTTP {exc.code}{suffix}"
        ) from exc
    except (TimeoutError, URLError, OSError) as exc:
        raise RuntimeError(f"Could not reach the Raspberry Pi Flask API: {exc}") from exc


@mcp.tool()
def check_coffee_machine() -> str:
    """Check whether the existing Flask API on the Raspberry Pi responds."""
    response = call_flask_api("/ping", timeout_seconds=5)
    return f"Coffee machine is reachable: {response}"


@mcp.tool()
def make_coffee() -> str:
    """Start one physical coffee cycle. Only call after a clear user request.

    Brewing takes about two minutes. If this call times out, the machine may
    still be working; check its state before attempting another brew.
    """
    response = call_flask_api(
        "/coffee", timeout_seconds=COFFEE_REQUEST_TIMEOUT_SECONDS
    )
    if response:
        return f"Coffee cycle finished: {response}"
    return "Coffee cycle finished."


@mcp.tool()
def clean_vacuum_living_room() -> str:
    """Start Roborock cleaning in the living room (segment 17).

    Only call after a clear user request. On timeout, check the vacuum before retrying.
    """
    response = call_flask_api(
        "/vacuum/living-room", timeout_seconds=VACUUM_REQUEST_TIMEOUT_SECONDS
    )
    return f"Living room vacuum command finished: {response or 'done'}"


@mcp.tool()
def clean_vacuum_hallway() -> str:
    """Start Roborock cleaning in the hallway (segment 19).

    Only call after a clear user request. On timeout, check the vacuum before retrying.
    """
    response = call_flask_api(
        "/vacuum/hallway", timeout_seconds=VACUUM_REQUEST_TIMEOUT_SECONDS
    )
    return f"Hallway vacuum command finished: {response or 'done'}"


@mcp.tool()
def clean_vacuum_kids_room() -> str:
    """Start Roborock cleaning in the kids' room (segment 1).

    Only call after a clear user request. On timeout, check the vacuum before retrying.
    """
    response = call_flask_api(
        "/vacuum/kids-room", timeout_seconds=VACUUM_REQUEST_TIMEOUT_SECONDS
    )
    return f"Kids' room vacuum command finished: {response or 'done'}"


@mcp.tool()
def clean_vacuum_bedroom() -> str:
    """Start Roborock cleaning in the bedroom (segment 18).

    Only call after a clear user request. On timeout, check the vacuum before retrying.
    """
    response = call_flask_api(
        "/vacuum/bedroom", timeout_seconds=VACUUM_REQUEST_TIMEOUT_SECONDS
    )
    return f"Bedroom vacuum command finished: {response or 'done'}"


@mcp.tool()
def clean_vacuum_workshop() -> str:
    """Start Roborock cleaning in the workshop (segment 16).

    Only call after a clear user request. On timeout, check the vacuum before retrying.
    """
    response = call_flask_api(
        "/vacuum/workshop", timeout_seconds=VACUUM_REQUEST_TIMEOUT_SECONDS
    )
    return f"Workshop vacuum command finished: {response or 'done'}"


@mcp.tool()
def clean_vacuum_atelier() -> str:
    """Start Roborock cleaning in the atelier (segment 3).

    Only call after a clear user request. On timeout, check the vacuum before retrying.
    """
    response = call_flask_api(
        "/vacuum/atelier", timeout_seconds=VACUUM_REQUEST_TIMEOUT_SECONDS
    )
    return f"Atelier vacuum command finished: {response or 'done'}"


if __name__ == "__main__":
    # This allowlist validates HTTP Host headers. Keep port 8091 off router
    # port-forwarding so the service remains reachable only on the home LAN.
    transport_security = TransportSecuritySettings(
        allowed_hosts=[
            "192.168.0.155:8091",
            "127.0.0.1:8091",
            "localhost:8091",
        ]
    )

    mcp.run(
        transport="streamable-http",
        host=MCP_BIND_HOST,
        port=MCP_PORT,
        transport_security=transport_security,
    )
