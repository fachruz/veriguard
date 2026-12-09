"""
x402 settlement step for VeriGuard.

x402 in one paragraph: a service answers a request with HTTP 402 and a
payment requirement; the agent signs a stablecoin transfer authorisation
naming a *facilitator* as sponsor; the facilitator verifies the signature,
pays the Concordium network fee (CCD) itself and submits the transfer —
so the agent settles in the token it holds and never needs to hold CCD.

This module is the settlement step that runs ONLY after the guard's
verify-before-you-pay checks and session-limit checks have passed. In
simulation mode it produces a clearly-marked simulated receipt. The live
facilitator call is a TODO: the testnet facilitator endpoint/setup was
distributed through the programme's workshop materials and was not
publicly verifiable during the build window, so no endpoint is guessed
here.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass


@dataclass
class SettlementReceipt:
    status: str  # "SETTLED" (simulated in demo mode)
    simulated: bool
    tx_reference: str
    facilitator: str
    note: str


def settle_x402(
    *,
    payer_did: str,
    payee_address: str,
    amount: int,
    asset: str = "TEST-STABLECOIN (simulated)",
    live: bool = False,
) -> SettlementReceipt:
    """Settle a payment over x402.

    In live mode this would: build the x402 payment payload, have the
    agent EOA sign the transfer authorisation, POST it to the facilitator,
    and return the on-chain reference (linkable from CCDExplorer).

    TODO(x402-live): point this at the real Concordium testnet x402
    facilitator once its endpoint and sponsored-token details are
    confirmed from the programme materials.
    """
    if live:
        raise NotImplementedError(
            "Live x402 settlement is not wired yet (TODO: testnet facilitator "
            "endpoint unconfirmed). Run with live=False for the simulation."
        )

    digest = hashlib.sha256(
        json.dumps(
            {"payer": payer_did, "payee": payee_address, "amount": amount, "asset": asset},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:16]

    return SettlementReceipt(
        status="SETTLED",
        simulated=True,
        tx_reference=f"simulated-tx-{digest}",
        facilitator="SIMULATED facilitator (sponsors the CCD fee in the live flow)",
        note="No real funds moved. In the live flow the facilitator pays the CCD "
        "network fee and this reference becomes a CCDExplorer transaction link.",
    )
