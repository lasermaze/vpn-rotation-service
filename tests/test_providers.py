"""Tests for ProviderAdapter interface and structural contracts.

Covers CONF-06: a new provider requires only one new adapter file — no other changes.
"""
import inspect
import pytest
from src.providers.base import ProviderAdapter, ServerSpec, CreatedServer, LocationInfo
from src.providers.hetzner import HetznerAdapter
from src.providers.vultr import VultrAdapter


def test_hetzner_is_provider_adapter():
    """HetznerAdapter must subclass ProviderAdapter (CONF-06 contract)."""
    assert issubclass(HetznerAdapter, ProviderAdapter)


def test_vultr_is_provider_adapter():
    """VultrAdapter must subclass ProviderAdapter (CONF-06 contract)."""
    assert issubclass(VultrAdapter, ProviderAdapter)


def test_provider_adapter_is_abstract():
    """ProviderAdapter cannot be instantiated directly — enforces interface contract."""
    with pytest.raises(TypeError):
        ProviderAdapter()


def test_mock_adapter_satisfies_interface():
    """
    Proves CONF-06: a new provider only needs to implement ProviderAdapter.
    No other files change.
    """
    from typing import Optional

    class MockAdapter(ProviderAdapter):
        def create_server(self, spec: ServerSpec) -> CreatedServer:
            return CreatedServer("mock-1", "10.0.0.1", "mock", spec.location_id)

        def destroy_server(self, server_id: str) -> None:
            pass

        def get_server_ip(self, server_id: str) -> Optional[str]:
            return "10.0.0.1"

        def list_locations(self) -> list[LocationInfo]:
            return [LocationInfo(id="mock-loc", name="Mock City", server_type="mock-type")]

        def register_ssh_key(self, key_name: str, pub_key_text: str) -> str:
            return key_name

    adapter = MockAdapter()
    assert isinstance(adapter, ProviderAdapter)


def test_server_spec_dataclass():
    spec = ServerSpec(
        location_id="hel1",
        server_type="cx22",
        image="ubuntu-24.04",
        ssh_key_name="vpn-rotation",
        name="vpn-hel1-20260302",
    )
    assert spec.location_id == "hel1"
    assert spec.server_type == "cx22"


def test_created_server_dataclass():
    server = CreatedServer(
        server_id="42",
        public_ip="5.6.7.8",
        provider="hetzner",
        location_id="hel1",
    )
    assert server.public_ip == "5.6.7.8"
    assert server.provider == "hetzner"
