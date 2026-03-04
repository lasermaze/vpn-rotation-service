import time
from typing import Optional

import vultr
from vultr import VultrException

from .base import CreatedServer, LocationInfo, ProviderAdapter, ServerSpec


class VultrAdapter(ProviderAdapter):
    def __init__(self, api_key: str) -> None:
        self._client = vultr.Vultr(api_key)

    def create_server(self, spec: ServerSpec) -> CreatedServer:
        inst = self._client.create_instance(
            region=spec.location_id,        # e.g. "ams", "fra"
            plan=spec.server_type,          # e.g. "vc2-1c-1gb"
            os_id=int(spec.image),          # numeric OS ID, e.g. 1743 (Ubuntu 24.04)
            sshkey_id=[spec.ssh_key_name],  # Vultr SSH key UUID
            label=spec.name,
            hostname=spec.name,
        )
        instance_id = inst["id"]
        # Poll until active + running (Vultr typically takes 60-120s)
        for _ in range(36):
            inst = self._client.get_instance(instance_id)
            if inst["status"] == "active" and inst["power_status"] == "running":
                break
            time.sleep(10)
        else:
            raise TimeoutError(f"Vultr instance {instance_id} did not start in 360s")
        return CreatedServer(
            server_id=instance_id,
            public_ip=inst["main_ip"],
            provider="vultr",
            location_id=spec.location_id,
        )

    def destroy_server(self, server_id: str) -> None:
        self._client.delete_instance(server_id)
        # Poll until gone (Vultr deletion is fast, usually <10s)
        for _ in range(20):
            try:
                self._client.get_instance(server_id)
                time.sleep(3)
            except VultrException as exc:
                if exc.status == 404:
                    return  # confirmed deleted
                raise  # 429/500/etc — real error, don't silently swallow
        raise TimeoutError(f"Vultr instance {server_id} deletion timed out")

    def get_server_ip(self, server_id: str) -> Optional[str]:
        try:
            return self._client.get_instance(server_id)["main_ip"]
        except VultrException:
            return None

    def list_locations(self) -> list[LocationInfo]:
        """Return all available Vultr regions."""
        return [
            LocationInfo(id=r["id"], name=r["city"], server_type="vc2-1c-1gb")
            for r in self._client.list_regions()
        ]

    def register_ssh_key(self, key_name: str, pub_key_text: str) -> str:
        """Register SSH public key with Vultr (idempotent by name). Returns key UUID."""
        pub_key_text = pub_key_text.strip()
        for key in self._client.list_keys():
            if key.get("name") == key_name:
                return key["id"]
        result = self._client.create_key(name=key_name, key=pub_key_text)
        return result["id"]
