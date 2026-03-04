from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class LocationInfo:
    id: str           # e.g. "hel1"
    name: str         # e.g. "Helsinki"
    server_type: str  # smallest available type for this provider


@dataclass
class ServerSpec:
    """Specification for a server to create."""
    location_id: str        # Provider-specific location ID (e.g. "hel1")
    server_type: str        # Provider-specific size (e.g. "cx22")
    image: str              # OS image (e.g. "ubuntu-24.04")
    ssh_key_name: str       # SSH key name registered with provider
    name: str               # Server name (e.g. "vpn-hel1-20260302")


@dataclass
class CreatedServer:
    """Result returned after a server is successfully created."""
    server_id: str          # Provider-specific server ID (for later destroy)
    public_ip: str          # IPv4 address of new server
    provider: str           # Provider name (e.g. "hetzner")
    location_id: str        # Location (e.g. "hel1")


class ProviderAdapter(ABC):
    """
    Abstract base class for all cloud provider adapters.

    To add a new provider (CONF-06):
    1. Create src/providers/{provider_name}.py
    2. Implement this interface
    3. No other files need to change.
    """

    @abstractmethod
    def create_server(self, spec: ServerSpec) -> CreatedServer:
        """Provision a new server and return its details. Blocks until server is running."""
        ...

    @abstractmethod
    def destroy_server(self, server_id: str) -> None:
        """Destroy an existing server by its provider ID. Blocks until deletion confirmed."""
        ...

    @abstractmethod
    def get_server_ip(self, server_id: str) -> Optional[str]:
        """Return current public IP of a server, or None if not found."""
        ...

    @abstractmethod
    def list_locations(self) -> list[LocationInfo]:
        """Return all currently available locations for this provider."""
        ...

    @abstractmethod
    def register_ssh_key(self, key_name: str, pub_key_text: str) -> str:
        """Register SSH public key with provider. Returns ssh_key_name for config."""
        ...
