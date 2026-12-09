"""
Concordium Agent Registry client for VeriGuard.

The registry is the source of truth for the "verify before you pay" check:
given a counterparty, VeriGuard needs its registry record — the anchored
ERC-8004 / CIS-8004 Agent Card, whether the Verified by Concordium badge is
attached, and which payout keys are bound to the registered identity.

Two implementations of the same interface live here:

* ``FixtureRegistryClient`` — reads a local JSON fixture (``fixtures.json``).
  This is what the simulation demo runs against. The fixture mirrors the
  shape of a real registry record so the guard logic is identical in both
  modes.

* ``LiveRegistryClient`` — the real thing. TODO: the exact read API of the
  Concordium Agent Registry (agent-registry.concordium.com) / its hosted
  MCP Server was not publicly documented in a form we could verify during
  the build window, so the live transport is stubbed with TODO markers
  rather than guessed endpoints. The interface (``lookup``) is the real
  one the guard depends on; only the transport is missing.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


def card_hash(card: dict) -> str:
    """SHA-256 of the canonical JSON encoding of an Agent Card.

    Canonical form: keys sorted, no insignificant whitespace, UTF-8.
    This is the value VeriGuard compares between the card a counterparty
    *presents* and the card *anchored* in the registry record.
    """
    canonical = json.dumps(card, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class RegistryRecord:
    """One agent's record as anchored in the Agent Registry."""

    did: str  # W3C decentralised identifier, e.g. "did:ccd:..."
    name: str
    badge_verified: bool  # Verified by Concordium badge attached?
    anchored_card: dict  # the Agent Card as anchored on-chain
    payout_address: str  # primary payout key from the registered card
    bound_addresses: list[str] = field(default_factory=list)  # extra keys bound via CIS-8

    @property
    def anchored_card_hash(self) -> str:
        return card_hash(self.anchored_card)

    def is_bound_payout(self, address: str) -> bool:
        addr = address.lower()
        if self.payout_address.lower() == addr:
            return True
        return any(a.lower() == addr for a in self.bound_addresses)


class RegistryClient:
    """The lookup interface the guard depends on. Implemented by both the
    fixture client (simulation) and the live client (testnet)."""

    def lookup_by_did(self, did: str) -> Optional[RegistryRecord]:
        raise NotImplementedError

    def lookup_by_name(self, name: str) -> list[RegistryRecord]:
        """All records carrying this display name. A list (not a single
        record) on purpose: lookalike merchants share the victim's name,
        and the guard must see every candidate."""
        raise NotImplementedError

    def lookup_by_address(self, address: str) -> Optional[RegistryRecord]:
        raise NotImplementedError


class FixtureRegistryClient(RegistryClient):
    """Simulation-mode registry backed by a local JSON fixture."""

    def __init__(self, fixture_path: Optional[Path] = None):
        path = fixture_path or (Path(__file__).parent / "fixtures.json")
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self._records: list[RegistryRecord] = [
            RegistryRecord(
                did=r["did"],
                name=r["name"],
                badge_verified=r["badgeVerified"],
                anchored_card=r["anchoredCard"],
                payout_address=r["payoutAddress"],
                bound_addresses=r.get("boundAddresses", []),
            )
            for r in data["agents"]
        ]

    def lookup_by_did(self, did: str) -> Optional[RegistryRecord]:
        for r in self._records:
            if r.did == did:
                return r
        return None

    def lookup_by_name(self, name: str) -> list[RegistryRecord]:
        return [r for r in self._records if r.name.lower() == name.lower()]

    def lookup_by_address(self, address: str) -> Optional[RegistryRecord]:
        for r in self._records:
            if r.is_bound_payout(address):
                return r
        return None


class LiveRegistryClient(RegistryClient):
    """Testnet registry client — transport NOT yet implemented.

    TODO(registry-live): wire this to the real Concordium Agent Registry
    read path once the registration exists. Known integration options from
    the official material (see README):
      1. The hosted Agent Registry MCP Server (tools for agent lookup /
         card read) — preferred if it exposes badge + anchored card hash.
      2. CCDExplorer / Concordium node queries against the registry
         contract (CIS-8004) once the registry contract index is known.
    Until then this class refuses loudly instead of silently falling back
    to fixture data — a payment guard must never mistake a simulation for
    the live registry.
    """

    def __init__(self, network: str = "testnet"):
        self.network = network

    def _not_implemented(self):
        raise NotImplementedError(
            "LiveRegistryClient transport is not wired yet "
            "(TODO: registry MCP Server / CIS-8004 contract reads). "
            "Use FixtureRegistryClient for the simulation demo."
        )

    def lookup_by_did(self, did: str) -> Optional[RegistryRecord]:
        self._not_implemented()

    def lookup_by_name(self, name: str) -> list[RegistryRecord]:
        self._not_implemented()

    def lookup_by_address(self, address: str) -> Optional[RegistryRecord]:
        self._not_implemented()
