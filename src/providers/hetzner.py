import time
from typing import Optional

from hcloud import Client
from hcloud.images import Image
from hcloud.locations import Location
from hcloud.server_types import ServerType
from hcloud.ssh_keys import SSHKey

from .base import CreatedServer, ProviderAdapter, ServerSpec


class HetznerAdapter(ProviderAdapter):
    """Hetzner Cloud provider adapter."""

    def __init__(self, api_key: str) -> None:
        self._client = Client(token=api_key)

    def create_server(self, spec: ServerSpec) -> CreatedServer:
        """Create a Hetzner server and wait until it reaches 'running' state."""
        response = self._client.servers.create(
            name=spec.name,
            server_type=ServerType(name=spec.server_type),
            image=Image(name=spec.image),
            location=Location(name=spec.location_id),
            ssh_keys=[SSHKey(name=spec.ssh_key_name)],
        )
        server = response.server
        # Poll until running (Hetzner typically takes 20-60 seconds)
        for _ in range(30):
            server = self._client.servers.get_by_id(server.id)
            if server.status == "running":
                break
            time.sleep(5)
        else:
            raise TimeoutError(f"Hetzner server {server.id} did not reach 'running' in 150s")

        return CreatedServer(
            server_id=str(server.id),
            public_ip=server.public_net.ipv4.ip,
            provider="hetzner",
            location_id=spec.location_id,
        )

    def destroy_server(self, server_id: str) -> None:
        """Delete a Hetzner server by ID and wait for deletion."""
        server = self._client.servers.get_by_id(int(server_id))
        if server is None:
            return  # Already gone
        action = server.delete()
        # Poll until deletion action completes
        for _ in range(20):
            action = self._client.actions.get_by_id(action.id)
            if action.status == "success":
                return
            if action.status == "error":
                raise RuntimeError(f"Hetzner server deletion failed: {action.error}")
            time.sleep(3)
        raise TimeoutError(f"Hetzner server {server_id} deletion timed out")

    def get_server_ip(self, server_id: str) -> Optional[str]:
        """Return public IPv4 of server, or None if not found."""
        server = self._client.servers.get_by_id(int(server_id))
        if server is None:
            return None
        return server.public_net.ipv4.ip
