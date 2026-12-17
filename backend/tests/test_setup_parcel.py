"""Tests for /internal/setup-parcel endpoint."""

from unittest.mock import AsyncMock, patch

import pytest


def _mock_settings(secret="s3cr3t"):
    """Helper: create a mock settings with the given internal_service_secret."""
    s = type("S", (), {"internal_service_secret": secret, "self_url": "http://x",
                        "api_prefix": "/api/v1/hydrology", "orion_ld_url": "http://o",
                        "orion_ld_context": "http://c"})
    return lambda: s


@pytest.mark.asyncio
async def test_wrong_secret_returns_401():
    """POST with wrong X-Internal-Service-Secret returns 401."""
    from app.api.setup import setup_parcel, SetupParcelRequest

    body = SetupParcelRequest(parcel_id="P-1", tenant_id="t-1", action="activate")
    req = type("R", (), {"headers": {"X-Internal-Service-Secret": "wrong"}, "client": None})()

    with patch("app.api.setup.get_settings", _mock_settings("real-secret")):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            await setup_parcel(req, body)
        assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_empty_configured_secret_fails_closed():
    """A blank configured internal secret rejects all callers (fail-closed)."""
    from app.api.setup import setup_parcel, SetupParcelRequest

    body = SetupParcelRequest(parcel_id="P-1", tenant_id="t-1", action="activate")
    req = type("R", (), {"headers": {"X-Internal-Service-Secret": ""}, "client": None})()

    with patch("app.api.setup.get_settings", _mock_settings("")):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            await setup_parcel(req, body)
        assert exc.value.status_code == 401


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("action", "message"),
    [("activate", "activated"), ("deactivate", "deactivate"), ("teardown", "teardown")],
)
async def test_valid_action_is_acknowledged_without_touching_the_broker(action, message):
    """Every action is acknowledged without a single outgoing HTTP request."""
    from app.api.setup import setup_parcel, SetupParcelRequest

    body = SetupParcelRequest(parcel_id="P-1", tenant_id="t-1", action=action)
    req = type("R", (), {"headers": {"X-Internal-Service-Secret": "s3cr3t"}, "client": None})()

    with patch("app.api.setup.get_settings", _mock_settings()), \
         patch("httpx.AsyncClient.send", new_callable=AsyncMock) as send:
        result = await setup_parcel(req, body)

    assert result["message"] == message
    assert result["parcel_id"] == "P-1"
    send.assert_not_called()


@pytest.mark.asyncio
async def test_invalid_action_returns_400():
    """Invalid action returns 400."""
    from app.api.setup import setup_parcel, SetupParcelRequest

    body = SetupParcelRequest(parcel_id="P-1", tenant_id="t-1", action="nuke")
    req = type("R", (), {"headers": {"X-Internal-Service-Secret": "s3cr3t"}, "client": None})()

    with patch("app.api.setup.get_settings", _mock_settings()):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            await setup_parcel(req, body)
        assert exc.value.status_code == 400
