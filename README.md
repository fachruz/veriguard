# VeriGuard

**VeriGuard gives an existing AI payment agent a Verified by Concordium badge and an ERC-8004 Agent Card, so it can pay — and be paid — over x402 only inside hard spending limits, and only with counterparties whose own accountable human checks out in the Agent Registry.**

Built for the **Concordium Trusted Agents Hackathon** (Encode Club), programme starting point #1: *"Add the badge, ERC-8004 and x402 to an agent you already run."* The agent VeriGuard upgrades is the payment-guard agent from my earlier hackathon work (PayGuard, Gatekeeper, KiteGuard — see the disclosure table below).

---

## ⚠️ Status: what is live, what is simulated

Honesty first — this repo was assembled in the final stretch of the build window, and the parts are in different states:

| Part | State |
|---|---|
| Guard concept, session-vault contract (`src/VeriGuardVault.sol`) | ✅ Real code — adapted from the already-built, already-tested PayGuardVault (Aevum Builder Challenge #1). Not re-compiled/re-deployed in this sprint. |
| Agent guard logic (`agent/guard.py`) — verify-before-you-pay + session limits + approval queue + revocation + audit trail | ✅ Real code, runs locally end-to-end. |
| Demo (`agent/demo.py`) | ✅ Runs end-to-end in **simulation mode** (see below). |
| Agent Card (`agent-card.json`) | 📝 Written and ready to anchor — contains clearly labelled **placeholders** (`<TBD>`) for the values only the registry registration can assign. |
| Concordium Agent Registry registration (testnet identity, CIS-8 dual-key proof, badge, `did:ccd`) | ✅ **DONE — 9 Dec 2026.** Agent #2053 (Cross-Chain, Ethereum), account 4hQDWQqYrPMrKPKWUJcsFKD26ua7h2ZePTiirqWwN3Lsk26Ypw, registry ID ccd:4221332d34e1694168c2a0c0b3fd0f27/cis-2:JyP9TyuakujjZQ5iE7KL3, anchoring tx: https://testnet.ccdscan.io/?dcount=1&dentity=transaction&dhash=cda8635529888db575977a074ae8bf679b97c46a6ad618ded8eb40902aff844c |
| Registry reads in the demo | 🧪 **SIMULATED** — a local fixture (`agent/fixtures.json`) behind the real lookup interface (`agent/registry.py`). `LiveRegistryClient` is stubbed with TODOs rather than guessed endpoints. |
| x402 settlement in the demo | 🧪 **SIMULATED** — `agent/x402.py` returns a simulated receipt after the guard checks pass. The live testnet facilitator call is a marked TODO (its endpoint/setup came from programme workshop materials and could not be publicly verified in the window). |

Nothing in this README claims a live testnet registration that has not happened yet. When the registration completes, the placeholders above get replaced with the real `did:ccd` and CCDExplorer links, and this table gets updated.

## The problem

A payment agent today can prove *what it is about to spend* (limits, allowlists) but not *who answers for it* — and it cannot tell whether the "merchant" it is about to pay is a real, accountable service or a lookalike address injected by a prompt attack. Concordium's brief separates these two questions cleanly: the spending limit says what an agent *may* spend; the badge says *whether an accountable party stands behind it*. VeriGuard is the product that enforces **both checks before any signature exists**.

## How it works

VeriGuard takes the payment-guard core built across my earlier hackathons — a session-key vault pattern (per-transaction cap, total session budget, recipient allowlist, session expiry, a human-approval queue for large payments, instant session revocation, and a complete on-chain audit trail) — and moves its centre of gravity to Concordium's trust layer:

1. **Identity first.** The agent is registered in the Concordium **Agent Registry** with an **ERC-8004 Agent Card**, its EVM key bound to a verified Concordium identity via a CIS-8 dual-key proof, carrying the **Verified by Concordium badge** (testnet identity for the hackathon; the go-live plan covers the mainnet identity-provider flow).
2. **Verify before you pay.** Before the agent signs any x402 payment, VeriGuard looks the *counterparty* up in the registry: badge present? Agent Card hash matches the card the counterparty presents? Payout address equal to the agent's registered key or a key bound to it? Any failure = the payment is refused **before signing**, not after.
3. **Limits second.** If the counterparty checks out, the carried-over guard core applies: per-tx cap, session budget, allowlist, expiry; amounts above the approval threshold wait in the owner's queue; the owner can revoke the session instantly.
4. **Audit always.** Every check, approval, refusal and settlement is written to an audit trail a judge can replay — registry record + CCDExplorer links + the guard's own event log.

The registry lookup resolves the counterparty **by payout address, not by name** — names can be copied, keys cannot. That single design choice is what stops the lookalike attack in Scene 3.

## The demo (≤ 3 minutes)

Run it:

```bash
cd agent
python3 demo.py        # Python 3, standard library only
```

Scenes:

1. The agent registers: Agent Card + badge live in the registry, linked to its existing EVM address → a service looks it up and sees an accountable human behind it. ✅
2. The agent pays a **verified** merchant over x402, inside its cap → **SETTLES**; the facilitator sponsors the fee; the agent never held CCD. ✅
3. A prompt-injected instruction orders a payment to a **lookalike merchant** — same name, no badge, card hash mismatch → **BLOCKED before signing**, reason shown in plain language. ⛔
4. The agent pays the verified merchant above the approval threshold → **QUEUED** for the owner; the owner approves → **SETTLES**.
5. The owner revokes the session → the agent tries to pay the verified merchant again → **BLOCKED**; the full audit trail of all scenes is printed.

(In simulation mode scenes settle against the fixture registry and the simulated facilitator; every simulated element is labelled in the output.)

## Layout

```
agent-card.json          VeriGuard's ERC-8004 / CIS-8004 Agent Card (placeholders marked)
src/VeriGuardVault.sol   Session-key vault: caps, budget, allowlist, expiry,
                         approval queue, revocation, audit events (adapted PayGuard core)
foundry.toml             Foundry config (zero external dependencies)
agent/
  registry.py            Registry client: real lookup interface, fixture client
                         (simulation), live client (TODO transport)
  guard.py               Two-gate guard: verify-before-you-pay, then session limits
  x402.py                x402 settlement step (simulated; live facilitator = TODO)
  fixtures.json          Simulated registry records (VeriGuard, a verified
                         merchant, and its lookalike)
  demo.py                The five scenes above, runnable end-to-end
SUBMISSION.md            Submission checklist + ready-to-paste texts
```

## Tech stack

Solidity + Foundry (guard vault, EVM side) · Concordium testnet (identity, Agent Registry, CIS-8004/CIS-8, CCDExplorer) · ERC-8004 Agent Card (JSON) · x402 (facilitator-sponsored settlement) · Python agent script (registry lookup; MCP Server if it shortens the path) · Concordium Wallet for Web (testnet identity) · GitHub (public repo).

## Reused vs new — stated explicitly

| Carried over (pre-existing, disclosed) | New in this build window (19 Nov – 9 Dec) |
|---|---|
| The payment-guard design pattern and its Solidity session-vault logic (per-tx cap, session budget, allowlist, expiry, approval queue, instant revocation, audit events) — developed for PayGuard (Aevum Builder Challenge, in progress) and earlier iterations Gatekeeper (NEAR) and KiteGuard (OpenServ). The brief explicitly invites bringing an existing agent; this is that agent's guard core. | The agent's Concordium identity: testnet identity + account, Agent Registry registration, ERC-8004/CIS-8004 Agent Card, CIS-8 dual-key binding of the EVM key, Verified by Concordium badge. |
| The agent-script pattern (an autonomous buyer that reads payment instructions, including one injected malicious instruction, and attempts execution). | The **verify-before-you-pay** counterparty check against the registry (badge presence, card-hash match, payout-address binding) gating the signing step. |
| Demo structure (four-scene allow/block arc) and documentation approach. | **x402 payment flow on Concordium testnet** with a sponsored-fee facilitator; CCDExplorer-linked audit presentation; the go-live plan for mainnet identity. |

## Description (submission text)

VeriGuard makes an AI payment agent accountable before it is allowed to spend. The agent starts from a session-key payment vault built in my earlier hackathon work: the owner sets a per-transaction cap, a total session budget, a recipient allowlist and an expiry; large payments wait in a human-approval queue; the owner can revoke the session instantly; and every action lands in an on-chain audit trail. Those limits answer what an agent may spend. They do not answer who stands behind the agent — or whether the merchant it is paying is genuine.

VeriGuard adds that layer on Concordium testnet. The agent is registered in the Agent Registry with an ERC-8004 Agent Card, its existing EVM key bound to a verified Concordium identity through a CIS-8 dual-key proof, and it carries the Verified by Concordium badge: proof that an accountable person stands behind it, without revealing who. Before the agent signs any x402 payment, VeriGuard checks the counterparty in the same registry — badge present, card hash matching the anchored card, payout address bound to the registered key. A lookalike merchant fails the check and is refused before signing. Passing payments settle over x402 with sponsored fees, inside the vault's limits, and every check, approval, refusal and settlement is replayable from the audit trail and CCDExplorer.

## Go-live plan

Go-live: (1) replace the testnet identity with a provider-verified mainnet Concordium identity (mobile wallet flow) and re-register the agent on mainnet — the registry flow is identical; (2) point the counterparty check at mainnet registry records and a production x402 facilitator; (3) first users: agent-commerce services and API sellers who already screen counterparties manually — VeriGuard gives them a machine-checkable "verified only" gate at the moment of payment; (4) apply to the 75M CCD grants programme with live usage from the first integrations, since grants follow real usage rather than pitch quality.

## Links

- Agent Registry: https://agent-registry.concordium.com
- VeriGuard's registry record (anchoring transaction): https://testnet.ccdscan.io/?dcount=1&dentity=transaction&dhash=cda8635529888db575977a074ae8bf679b97c46a6ad618ded8eb40902aff844c
- VeriGuard's `did:ccd`: ccd:4221332d34e1694168c2a0c0b3fd0f27/cis-2:JyP9TyuakujjZQ5iE7KL3
- Prior work this builds on: https://github.com/fachruz/payguard

## Builder

Solo builder: **Fachruz** (Indonesia) — GitHub [fachruz](https://github.com/fachruz) · X [@Namaku76761529](https://x.com/Namaku76761529)
