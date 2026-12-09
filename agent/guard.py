"""
VeriGuard guard core (agent side).

Two gates, in order, before any payment signature exists:

  Gate 1 — IDENTITY (new in VeriGuard): verify-before-you-pay against the
           Concordium Agent Registry. The counterparty record that owns
           the payout address must (a) exist, (b) carry the Verified by
           Concordium badge, (c) anchor exactly the Agent Card the
           counterparty presents (card-hash match), and (d) bind the
           payout address to the registered identity.

  Gate 2 — LIMITS (carried over from PayGuard): the session rules mirrored
           from VeriGuardVault.sol — per-transaction cap, total session
           budget, recipient allowlist, session expiry, human-approval
           queue above a threshold, instant revocation by the owner.

Every decision — pass, queue, refusal, settlement — is appended to an
audit log, mirroring the vault's on-chain events.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from registry import RegistryClient, RegistryRecord, card_hash
from x402 import SettlementReceipt, settle_x402


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------

@dataclass
class AuditEntry:
    seq: int
    event: str
    detail: str


class AuditLog:
    def __init__(self):
        self.entries: list[AuditEntry] = []

    def record(self, event: str, detail: str) -> AuditEntry:
        entry = AuditEntry(seq=len(self.entries) + 1, event=event, detail=detail)
        self.entries.append(entry)
        return entry

    def render(self) -> str:
        lines = ["--- AUDIT TRAIL (mirrors the vault's on-chain events) ---"]
        for e in self.entries:
            lines.append(f"[{e.seq:02d}] {e.event}: {e.detail}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Session — mirrors VeriGuardVault.sol session semantics
# ---------------------------------------------------------------------------

@dataclass
class Session:
    agent_did: str
    per_tx_cap: int
    approval_threshold: int
    session_budget: int
    allowlist: set[str]
    expiry: float  # unix timestamp
    spent: int = 0
    revoked: bool = False

    def is_active(self, now: Optional[float] = None) -> bool:
        now = time.time() if now is None else now
        return not self.revoked and now < self.expiry


class PaymentStatus(Enum):
    SETTLED = "SETTLED"
    QUEUED = "QUEUED"  # waiting for owner approval (above threshold)
    REFUSED = "REFUSED"  # refused before signing — no signature ever existed
    REJECTED = "REJECTED"  # owner rejected a queued payment


@dataclass
class PaymentInstruction:
    """A payment the agent has been told to make — possibly by a
    prompt-injected instruction. Treated as untrusted input."""

    counterparty_name: str
    presented_card: dict
    payout_address: str
    amount: int
    memo: str = ""


@dataclass
class PaymentResult:
    status: PaymentStatus
    reason: str
    payment_id: Optional[int] = None
    receipt: Optional[SettlementReceipt] = None
    record: Optional[RegistryRecord] = None


@dataclass
class QueuedPayment:
    payment_id: int
    instruction: PaymentInstruction
    record: RegistryRecord


# ---------------------------------------------------------------------------
# Gate 1 — verify before you pay
# ---------------------------------------------------------------------------

@dataclass
class Verification:
    ok: bool
    reason: str
    record: Optional[RegistryRecord] = None


def verify_counterparty(
    registry: RegistryClient, instruction: PaymentInstruction
) -> Verification:
    """The identity gate. Returns ok=False with a plain-language reason on
    the first failed check; the caller must refuse BEFORE signing."""

    # Who would actually receive the money? Resolve the record by the
    # payout address — names can be copied, keys cannot.
    record = registry.lookup_by_address(instruction.payout_address)
    if record is None:
        return Verification(
            False,
            f"counterparty payout address {instruction.payout_address} is not "
            "registered in the Agent Registry — no accountable identity behind it",
        )

    # (a) Badge present?
    if not record.badge_verified:
        return Verification(
            False,
            f"registry record {record.did} ('{record.name}') has NO Verified by "
            "Concordium badge — no verified human stands behind this counterparty",
            record,
        )

    # (b) Card hash match: the card presented to us must be exactly the
    # card anchored in the registry for this identity.
    presented_hash = card_hash(instruction.presented_card)
    if presented_hash != record.anchored_card_hash:
        return Verification(
            False,
            "presented Agent Card does NOT match the card anchored in the "
            f"registry (presented sha256:{presented_hash[:12]}… vs anchored "
            f"sha256:{record.anchored_card_hash[:12]}…) — possible lookalike",
            record,
        )

    # (c) Payout binding: the address being paid must be bound to the
    # registered identity (primary payout key or a CIS-8-bound key).
    if not record.is_bound_payout(instruction.payout_address):
        return Verification(
            False,
            f"payout address {instruction.payout_address} is not bound to "
            f"registry identity {record.did}",
            record,
        )

    return Verification(
        True,
        f"counterparty verified: {record.did} ('{record.name}'), badge present, "
        "card hash matches the anchored card, payout address bound",
        record,
    )


# ---------------------------------------------------------------------------
# The agent
# ---------------------------------------------------------------------------

class VeriGuardAgent:
    def __init__(self, registry: RegistryClient, session: Session, audit: AuditLog):
        self.registry = registry
        self.session = session
        self.audit = audit
        self._next_payment_id = 1
        self._queue: dict[int, QueuedPayment] = {}

    # -- agent action ------------------------------------------------------

    def pay(self, instruction: PaymentInstruction) -> PaymentResult:
        s = self.session

        # Gate 1 — identity first. A failure here means no signature is
        # ever produced, whatever the limits would have allowed.
        v = verify_counterparty(self.registry, instruction)
        if not v.ok:
            self.audit.record(
                "REFUSED_BEFORE_SIGNING",
                f"pay {instruction.amount} to '{instruction.counterparty_name}' "
                f"({instruction.payout_address}) — {v.reason}",
            )
            return PaymentResult(PaymentStatus.REFUSED, v.reason, record=v.record)
        self.audit.record("COUNTERPARTY_VERIFIED", v.reason)

        # Gate 2 — session limits (mirrors VeriGuardVault.sol `pay`).
        if s.revoked:
            return self._refuse_limits(instruction, "session revoked by the owner")
        if not s.is_active():
            return self._refuse_limits(instruction, "session expired")
        if instruction.payout_address.lower() not in {a.lower() for a in s.allowlist}:
            return self._refuse_limits(
                instruction,
                f"recipient {instruction.payout_address} is not on the session allowlist",
            )
        if instruction.amount <= 0:
            return self._refuse_limits(instruction, "payment amount is zero")
        if instruction.amount > s.per_tx_cap:
            return self._refuse_limits(
                instruction,
                f"amount {instruction.amount} exceeds the per-transaction cap {s.per_tx_cap}",
            )
        if s.spent + instruction.amount > s.session_budget:
            return self._refuse_limits(
                instruction,
                f"amount {instruction.amount} exceeds the remaining session budget "
                f"({s.session_budget - s.spent} of {s.session_budget} left)",
            )

        payment_id = self._next_payment_id
        self._next_payment_id += 1

        if instruction.amount > s.approval_threshold:
            self._queue[payment_id] = QueuedPayment(payment_id, instruction, v.record)
            self.audit.record(
                "PAYMENT_QUEUED",
                f"payment #{payment_id}: {instruction.amount} to {instruction.payout_address} "
                f"is above the approval threshold {s.approval_threshold} — waiting for the owner",
            )
            return PaymentResult(
                PaymentStatus.QUEUED,
                f"amount {instruction.amount} is above the approval threshold "
                f"{s.approval_threshold}; queued for the owner",
                payment_id=payment_id,
                record=v.record,
            )

        return self._settle(payment_id, instruction, v.record)

    # -- owner actions -----------------------------------------------------

    def approve(self, payment_id: int) -> PaymentResult:
        qp = self._queue.pop(payment_id, None)
        if qp is None:
            return PaymentResult(PaymentStatus.REJECTED, f"payment #{payment_id} is not queued")
        s = self.session
        if s.revoked or not s.is_active():
            self.audit.record(
                "PAYMENT_REJECTED",
                f"payment #{payment_id} can no longer execute — session not active",
            )
            return PaymentResult(PaymentStatus.REJECTED, "session no longer active")
        if s.spent + qp.instruction.amount > s.session_budget:
            self.audit.record(
                "PAYMENT_REJECTED",
                f"payment #{payment_id} exceeds the remaining session budget",
            )
            return PaymentResult(PaymentStatus.REJECTED, "exceeds remaining session budget")
        self.audit.record("PAYMENT_APPROVED", f"owner approved queued payment #{payment_id}")
        return self._settle(payment_id, qp.instruction, qp.record)

    def reject(self, payment_id: int) -> PaymentResult:
        qp = self._queue.pop(payment_id, None)
        if qp is None:
            return PaymentResult(PaymentStatus.REJECTED, f"payment #{payment_id} is not queued")
        self.audit.record(
            "PAYMENT_REJECTED",
            f"owner rejected queued payment #{payment_id} ({qp.instruction.amount} to "
            f"{qp.instruction.payout_address}); no funds moved",
        )
        return PaymentResult(PaymentStatus.REJECTED, "rejected by the owner", payment_id=payment_id)

    def revoke_session(self) -> None:
        self.session.revoked = True
        self.audit.record(
            "SESSION_REVOKED",
            f"owner revoked the session instantly (spent so far: {self.session.spent})",
        )

    # -- internals ----------------------------------------------------------

    def _refuse_limits(self, instruction: PaymentInstruction, reason: str) -> PaymentResult:
        self.audit.record(
            "REFUSED_BY_LIMITS",
            f"pay {instruction.amount} to {instruction.payout_address} — {reason}",
        )
        return PaymentResult(PaymentStatus.REFUSED, reason)

    def _settle(
        self, payment_id: int, instruction: PaymentInstruction, record: RegistryRecord
    ) -> PaymentResult:
        receipt = settle_x402(
            payer_did=self.session.agent_did,
            payee_address=instruction.payout_address,
            amount=instruction.amount,
        )
        self.session.spent += instruction.amount
        self.audit.record(
            "PAYMENT_SETTLED",
            f"payment #{payment_id}: {instruction.amount} to {instruction.payout_address} "
            f"({record.did}) settled over x402 — ref {receipt.tx_reference} "
            f"[{'SIMULATED' if receipt.simulated else 'LIVE'}]",
        )
        return PaymentResult(
            PaymentStatus.SETTLED,
            "verified counterparty, inside session limits — settled over x402",
            payment_id=payment_id,
            receipt=receipt,
            record=record,
        )
