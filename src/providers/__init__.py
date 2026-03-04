from .base import ProviderAdapter
from .hetzner import HetznerAdapter
from .vultr import VultrAdapter

_REGISTRY: dict[str, type[ProviderAdapter]] = {
    "hetzner": HetznerAdapter,
    "vultr": VultrAdapter,
}


def get_adapter(provider_name: str, api_key: str) -> ProviderAdapter:
    cls = _REGISTRY.get(provider_name)
    if cls is None:
        raise ValueError(f"Unknown provider {provider_name!r}. Known: {list(_REGISTRY)}")
    return cls(api_key=api_key)
