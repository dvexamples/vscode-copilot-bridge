"""Integration test fixtures.

Requires Copilot Bridge to be enabled in VS Code with:
- bridge.port: 7567 (or set BRIDGE_PORT env var)
- bridge.token: set (use BRIDGE_TOKEN env var in tests)
"""

import os

import pytest

from copilot_bridge import CopilotBridgeClient


@pytest.fixture(scope="module")
def bridge_url():
    """Bridge base URL from env or default."""
    port = os.environ.get("BRIDGE_PORT", "7567")
    return f"http://127.0.0.1:{port}"


@pytest.fixture(scope="module")
def bridge_token():
    """Bridge token from env."""
    return os.environ.get("BRIDGE_TOKEN", "")


@pytest.fixture(scope="module")
def client(bridge_url, bridge_token):
    """Client configured for integration tests."""
    if not bridge_token:
        pytest.fail(
            "BRIDGE_TOKEN not set; enable bridge in VS Code, set bridge.token, "
            "and run with BRIDGE_PORT and BRIDGE_TOKEN env vars"
        )
    return CopilotBridgeClient(base_url=bridge_url, token=bridge_token, timeout=30.0)
