"""Tests for pure helpers."""

from unittest.mock import AsyncMock

from veeam_one import supports

from custom_components.veeam_one.coordinator import (
    COLLECTIONS,
    OPERATIONS,
    as_dict,
    is_problem,
    operations_for,
    resource_name,
)
from custom_components.veeam_one.entity import active_alarms, parse_timestamp
from custom_components.veeam_one.sdk import API_VERSIONS, SdkClient
from custom_components.veeam_one.sensor import _number


def test_as_dict():
    assert as_dict({"totalCount": 1})["totalCount"] == 1
    assert as_dict(None) == {}


def test_every_operation_exists_in_the_sdk():
    for version in API_VERSIONS:
        for operation in operations_for(version):
            assert supports(version, operation), (version, operation)


def test_operations_for_gates_newer_collections_by_api_version():
    gated = COLLECTIONS["application_backups"].operation
    assert gated not in operations_for("2.3")
    assert gated in operations_for("2.4")
    assert set(operations_for("2.4")) == set(OPERATIONS)


def test_device_collections_name_their_own_id_and_status():
    assert COLLECTIONS["m365_repositories"].id_key == "backupRepositoryId"
    assert COLLECTIONS["copy_jobs"].id_key == "backupCopyJobUid"
    assert COLLECTIONS["servers"].status_key == "connectionState"
    # Users, VMs and protected objects are only counted.
    assert COLLECTIONS["m365_users"].id_key is None
    assert COLLECTIONS["vsphere_vms"].id_key is None


def test_is_problem_matches_whole_statuses():
    assert is_problem("Failed") is True
    assert is_problem("Disconnected") is True
    assert is_problem("NotResponding") is True
    assert is_problem("Connected") is False
    assert is_problem("Success") is False
    assert is_problem("Running") is False
    assert is_problem("Unknown") is None
    assert is_problem(None) is None


def test_resource_name_falls_back_cleanly():
    assert resource_name({"name": "Nightly"}, "fallback") == "Nightly"
    assert resource_name({}, "fallback") == "fallback"


def test_active_alarms_filter_on_status():
    data = {
        "alarms": [
            {"status": "Error"},
            {"status": "Warning"},
            {"status": "Resolved"},
            {"status": "Information"},
        ]
    }
    assert len(active_alarms(data)) == 2
    assert active_alarms(data, "Error") == [{"status": "Error"}]


def test_license_usage_strings_become_numbers():
    assert _number("12") == 12
    assert _number("2.5") == 2.5
    assert _number(None) is None
    assert _number("n/a") is None


def test_parse_timestamp_assumes_utc():
    assert parse_timestamp("2026-01-01T00:00:00").tzinfo is not None
    assert parse_timestamp("garbage") is None
    assert parse_timestamp(None) is None


async def test_sdk_client_drops_unset_params_and_trailing_underscores():
    client = SdkClient(
        base_url="https://one.example:1239",
        username="u",
        password="p",
        api_version="2.3",
        verify_tls=False,
        timeout=5.0,
    )
    inner = AsyncMock(return_value={"version": "13"})
    client._client = AsyncMock(call_raw=inner)
    assert await client.call("about_get_service_info", limit=5, filter_=None, type_="x") == {
        "version": "13"
    }
    inner.assert_awaited_with("about_get_service_info", {"limit": 5, "type": "x"}, None)
    await client.close()
    assert client._client is None
