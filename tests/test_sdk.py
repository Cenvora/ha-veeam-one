"""The veeam-one 1.2 guards reach the SDK client."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from unittest.mock import AsyncMock, patch

from custom_components.veeam_one.sdk import create_client

DATA = {"host": "one.example", "port": 1239, "username": "user", "password": "pass"}
SDK = "custom_components.veeam_one.sdk.VeeamClient"


async def _connect_kwargs(data: Mapping[str, Any]) -> Mapping[str, Any]:
    with patch(SDK) as sdk:
        sdk.return_value.connect = AsyncMock()
        await create_client(data, "2.3").connect()
    return sdk.call_args.kwargs


async def test_guards_are_on_by_default() -> None:
    kwargs = await _connect_kwargs(DATA)
    assert kwargs["follow_redirects"] is False
    assert kwargs["max_response_bytes"] == 16 * 1024 * 1024


async def test_follow_redirects_can_be_enabled() -> None:
    kwargs = await _connect_kwargs({**DATA, "follow_redirects": True})
    assert kwargs["follow_redirects"] is True
    assert kwargs["max_response_bytes"] == 16 * 1024 * 1024


async def test_unlimited_response_size_lifts_the_cap() -> None:
    kwargs = await _connect_kwargs({**DATA, "unlimited_response_size": True})
    assert kwargs["max_response_bytes"] == 0
    assert kwargs["follow_redirects"] is False


async def test_explicit_false_keeps_the_guards() -> None:
    kwargs = await _connect_kwargs(
        {**DATA, "follow_redirects": False, "unlimited_response_size": False}
    )
    assert kwargs["follow_redirects"] is False
    assert kwargs["max_response_bytes"] == 16 * 1024 * 1024
