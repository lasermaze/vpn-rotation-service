"""
Unit tests for install.py pure helper functions.

These tests cover only deterministic, I/O-free functions:
- _generate_reality_keypair()
- _derive_public_key()
- _build_rotation_queue()

No network, no cloud API, no filesystem access required.
"""
import base64
import pytest

from install import (
    _build_rotation_queue,
    _derive_public_key,
    _generate_reality_keypair,
)


# ── Reality keypair generation ──────────────────────────────────────────────

class TestGenerateRealityKeypair:
    def test_returns_two_strings(self):
        result = _generate_reality_keypair()
        assert isinstance(result, tuple)
        assert len(result) == 2
        priv, pub = result
        assert isinstance(priv, str)
        assert isinstance(pub, str)

    def test_no_padding(self):
        priv, pub = _generate_reality_keypair()
        assert "=" not in priv, f"private key must not have padding: {priv!r}"
        assert "=" not in pub, f"public key must not have padding: {pub!r}"

    def test_key_length(self):
        """32 raw bytes → 43 chars in base64url-no-padding (ceil(32*4/3) = 43)."""
        priv, pub = _generate_reality_keypair()
        assert len(priv) == 43, f"private key length {len(priv)} != 43"
        assert len(pub) == 43, f"public key length {len(pub)} != 43"

    def test_base64url_decodable(self):
        """Keys must be valid base64url (decodable to 32 bytes after re-padding)."""
        priv, pub = _generate_reality_keypair()
        for key, label in [(priv, "private"), (pub, "public")]:
            padded = key + "=" * (4 - len(key) % 4 % 4)
            raw = base64.urlsafe_b64decode(padded)
            assert len(raw) == 32, f"{label} key decodes to {len(raw)} bytes, expected 32"

    def test_unique_each_call(self):
        """Two calls must produce different private keys (not hardcoded)."""
        priv1, _ = _generate_reality_keypair()
        priv2, _ = _generate_reality_keypair()
        assert priv1 != priv2, "Two calls returned identical private keys — check RNG"


# ── Public key derivation ────────────────────────────────────────────────────

class TestDerivePublicKey:
    def test_roundtrip(self):
        """Derived public key must match the public key from generation."""
        priv, pub = _generate_reality_keypair()
        derived = _derive_public_key(priv)
        assert derived == pub, f"Derived public key {derived!r} != expected {pub!r}"

    def test_derived_no_padding(self):
        priv, _ = _generate_reality_keypair()
        derived = _derive_public_key(priv)
        assert "=" not in derived, f"Derived public key must not have padding: {derived!r}"

    def test_derived_correct_length(self):
        priv, _ = _generate_reality_keypair()
        derived = _derive_public_key(priv)
        assert len(derived) == 43, f"Derived public key length {len(derived)} != 43"

    def test_deterministic(self):
        """Same private key always yields the same public key."""
        priv, _ = _generate_reality_keypair()
        pub_a = _derive_public_key(priv)
        pub_b = _derive_public_key(priv)
        assert pub_a == pub_b


# ── Rotation queue building ──────────────────────────────────────────────────

class TestBuildRotationQueue:
    def test_single_provider_two_locations(self):
        providers = {
            "hetzner": {"locations": [{"id": "hel1"}, {"id": "nbg1"}]},
        }
        queue = _build_rotation_queue(providers)
        assert queue == ["hetzner:hel1", "hetzner:nbg1"]

    def test_two_providers_equal_locations(self):
        providers = {
            "hetzner": {"locations": [{"id": "hel1"}, {"id": "nbg1"}]},
            "vultr": {"locations": [{"id": "ams"}, {"id": "fra"}]},
        }
        queue = _build_rotation_queue(providers)
        assert queue == ["hetzner:hel1", "vultr:ams", "hetzner:nbg1", "vultr:fra"]

    def test_unequal_location_counts(self):
        """Provider with fewer locations should not produce None entries."""
        providers = {
            "hetzner": {"locations": [{"id": "hel1"}, {"id": "nbg1"}]},
            "vultr": {"locations": [{"id": "ams"}]},
        }
        queue = _build_rotation_queue(providers)
        assert queue == ["hetzner:hel1", "vultr:ams", "hetzner:nbg1"]
        assert None not in queue

    def test_three_providers_one_location_each(self):
        providers = {
            "hetzner": {"locations": [{"id": "hel1"}]},
            "vultr": {"locations": [{"id": "ams"}]},
            "custom": {"locations": [{"id": "loc1"}]},
        }
        queue = _build_rotation_queue(providers)
        assert queue == ["hetzner:hel1", "vultr:ams", "custom:loc1"]

    def test_single_provider_single_location(self):
        providers = {"hetzner": {"locations": [{"id": "hel1"}]}}
        queue = _build_rotation_queue(providers)
        assert queue == ["hetzner:hel1"]

    def test_queue_format_is_colon_separated(self):
        """All entries must be in 'provider:location_id' format."""
        providers = {
            "hetzner": {"locations": [{"id": "hel1"}]},
            "vultr": {"locations": [{"id": "ams"}]},
        }
        queue = _build_rotation_queue(providers)
        for entry in queue:
            assert ":" in entry, f"Entry {entry!r} missing ':' separator"
            parts = entry.split(":", 1)
            assert len(parts) == 2
            assert parts[0] in ("hetzner", "vultr")
