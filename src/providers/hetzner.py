import base64
import hashlib
import time
from typing import Optional

from hcloud import APIException, Client
from hcloud.images import Image
from hcloud.locations import Location
from hcloud.server_types import ServerType
from hcloud.ssh_keys import SSHKey

from .base import CreatedServer, LocationInfo, ProviderAdapter, ServerSpec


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
        try:
            server = self._client.servers.get_by_id(int(server_id))
        except APIException as e:
            if e.code == "not_found":
                return  # Already gone
            raise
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

    def list_locations(self) -> list[LocationInfo]:
        """Return all available Hetzner locations with the smallest non-deprecated server type."""
        server_types = self._client.server_types.get_all()
        non_deprecated = {st.name for st in server_types if not st.deprecation}
        preferred = ("cx23", "cpx11", "cx33")
        server_type = next((s for s in preferred if s in non_deprecated), next(iter(non_deprecated), "cx23"))
        return [
            LocationInfo(id=loc.name, name=loc.city, server_type=server_type)
            for loc in self._client.locations.get_all()
        ]

    def register_ssh_key(self, key_name: str, pub_key_text: str) -> str:
        """Register SSH public key with Hetzner (idempotent by fingerprint). Returns key name."""
        pub_key_text = pub_key_text.strip()
        parts = pub_key_text.split()
        if len(parts) < 2:
            raise ValueError(f"Malformed public key: {pub_key_text!r}")
        raw_bytes = base64.b64decode(parts[1])
        md5_hex = hashlib.md5(raw_bytes).hexdigest()
        fingerprint = ":".join(md5_hex[i:i+2] for i in range(0, len(md5_hex), 2))
        existing = self._client.ssh_keys.get_all(fingerprint=fingerprint)
        if existing:
            return existing[0].name
        created = self._client.ssh_keys.create(name=key_name, public_key=pub_key_text)
        return created.name
