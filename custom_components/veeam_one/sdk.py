"""The integration's view of veeam-one 1.x.

veeam-one 1.x is one Rust-backed client for every API revision. Its raw calls (``call_raw``)
answer with plain dicts keyed by the wire's camelCase names, which is what the coordinator
already stores, and raise on an error status. They skip the SDK's Pydantic models, so every
field the server sends reaches the coordinator. Which operations a version has comes from
the SDK's own table (:func:`veeam_one.supports`), so nothing here imports per-version modules
and nothing blocks the event loop.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME

from veeam_one import (
    DEFAULT_PORTS,
    KNOWN_VERSIONS,
    ApiError,
    AuthError,
    SessionError,
    TransportError,
    VeeamClient,
    VeeamError,
    detect_api_version,
    detect_rest_api,
    supports,
)

from .const import (
    CONF_FOLLOW_REDIRECTS,
    CONF_UNLIMITED_RESPONSE,
    CONF_VERIFY_SSL,
    DEFAULT_FOLLOW_REDIRECTS,
    DEFAULT_UNLIMITED_RESPONSE,
    DEFAULT_VERIFY_SSL,
    MAX_RESPONSE_BYTES,
    REQUEST_TIMEOUT,
)

__all__ = [
    "API_VERSIONS",
    "DEFAULT_PORTS",
    "ApiError",
    "AuthError",
    "SdkClient",
    "SessionError",
    "TransportError",
    "VeeamError",
    "create_client",
    "detect_api_version",
    "detect_rest_api",
    "fetch",
    "supports",
]

API_VERSIONS: tuple[str, ...] = tuple(KNOWN_VERSIONS)


class SdkClient:
    """One Veeam ONE session, created by :meth:`connect`.

    ``call`` returns the decoded JSON. Errors raise: :class:`TransportError`,
    :class:`AuthError`, :class:`SessionError` and :class:`ApiError` for an error status.
    """

    def __init__(
        self,
        *,
        base_url: str,
        username: str,
        password: str,
        api_version: str,
        verify_tls: bool,
        timeout: float,
        follow_redirects: bool = DEFAULT_FOLLOW_REDIRECTS,
        unlimited_response: bool = DEFAULT_UNLIMITED_RESPONSE,
    ) -> None:
        self._base_url = base_url
        self._username = username
        self._password = password
        self.api_version = api_version
        self._verify_tls = verify_tls
        self._timeout = timeout
        self._follow_redirects = follow_redirects
        self._unlimited_response = unlimited_response
        self._client: VeeamClient | None = None

    async def connect(self) -> None:
        """Log in. Raises AuthError when the credentials are refused."""
        client = VeeamClient(
            self._base_url,
            api_version=self.api_version,
            verify_ssl=self._verify_tls,
            username=self._username,
            password=self._password,
            timeout=self._timeout,
            follow_redirects=self._follow_redirects,
            # 0 lifts the cap
            max_response_bytes=0 if self._unlimited_response else MAX_RESPONSE_BYTES,
        )
        await client.connect()
        self._client = client

    async def call(self, operation: str, **kwargs: Any) -> Any:
        """Call an operation by its snake_case name; ``None`` arguments are left out."""
        if self._client is None:
            raise SessionError("not connected")
        body = kwargs.pop("body", None)
        params = {name.rstrip("_"): value for name, value in kwargs.items() if value is not None}
        return await self._client.call_raw(operation, params or None, body)

    async def close(self) -> None:
        """Log out, revoking the session. Never raises: it runs on unload and after failures."""
        client, self._client = self._client, None
        if client is None:
            return
        try:
            await client.logout()
        except Exception:  # noqa: BLE001 - the session is gone either way
            return


def create_client(data: Mapping[str, Any], api_version: str) -> SdkClient:
    """A client for a config entry's (or a flow's) connection details."""
    return SdkClient(
        base_url=f"https://{data[CONF_HOST]}:{data[CONF_PORT]}",
        username=data[CONF_USERNAME],
        password=data[CONF_PASSWORD],
        api_version=api_version,
        verify_tls=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)),
        timeout=REQUEST_TIMEOUT,
        follow_redirects=bool(data.get(CONF_FOLLOW_REDIRECTS, DEFAULT_FOLLOW_REDIRECTS)),
        unlimited_response=bool(data.get(CONF_UNLIMITED_RESPONSE, DEFAULT_UNLIMITED_RESPONSE)),
    )


async def fetch(client: SdkClient, operation: str, **kwargs: Any) -> Any:
    """Call an operation and return its decoded JSON."""
    return await client.call(operation, **kwargs)
