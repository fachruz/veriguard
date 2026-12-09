# VeriGuard — Submission checklist

**Event:** Concordium Trusted Agents Hackathon (Encode Club)
**Deadline:** 9 Dec 2026, 23:59 UTC (= 10 Dec 2026, 06:59 WIB) — the platform locks at the deadline.
**Project:** VeriGuard — solo builder Fachruz (Checkpoint 1 submitted 18 Nov 2026).

Official deliverables (from the Concordium programme article) and their status:

| # | Deliverable | Status |
|---|---|---|
| 1 | Description | ✅ Ready — text below, ready to paste |
| 2 | Public code repository | 📦 Repo prepared locally (`veriguard/`); **owner must publish it** (create public GitHub repo `veriguard` under `fachruz` and push) |
| 3 | Demo video, up to 3 minutes | ⏳ Not recorded yet — script = the five scenes of `agent/demo.py` (run it and screen-record; if the registry registration completes in time, open the video with the real registry record + CCDExplorer page) |
| 4 | CCDExplorer link | ⏳ **Blocked on the owner's registry registration** (wallet step) — the link exists only once the Agent Card anchoring transaction is on testnet |
| 5 | Short plan for going live | ✅ Ready — text below, ready to paste |

## Owner action list (in order)

1. **Concordium Wallet for Web** → switch to **Testnet** → create identity via the **"Concordium testnet IP"** (no real ID needed on testnet) → create an account.
2. In the wallet: **Activity → Request CCD** → claim the 2,000 test CCD faucet drop.
3. Finalise `agent-card.json` in this repo: replace the placeholder service endpoints with the real agent endpoint (or a project page URL), confirm the EVM address to bind.
4. **agent-registry.concordium.com** → connect the Concordium wallet → register the agent with the card → sign with the agent's EVM wallet (CIS-8 dual-key proof) → registration is free (sponsored).
5. Copy back into this repo: the assigned **`did:ccd`**, the agent ID, and the **CCDExplorer link** of the anchoring transaction → replace every `<TBD>` in `agent-card.json`, `README.md`, and this file.
6. Publish the repo publicly on GitHub (`fachruz/veriguard`).
7. Record the ≤3-minute demo video (scenes in README) and upload it (e.g. YouTube, unlisted is fine if the platform accepts links).
8. Submit on the Encode Club programme page before **9 Dec 23:59 UTC**: description + go-live plan (below), repo link, video link, CCDExplorer link.

> ⚠️ Do **not** use the XDC AI verification path (it charges 3 USDC, non-refundable) — that is not the Concordium registry path this hackathon uses. Registry registration itself is free.

---

## 1 — Description (ready to paste)

VeriGuard makes an AI payment agent accountable before it is allowed to spend. The agent starts from a session-key payment vault built in my earlier hackathon work: the owner sets a per-transaction cap, a total session budget, a recipient allowlist and an expiry; large payments wait in a human-approval queue; the owner can revoke the session instantly; and every action lands in an on-chain audit trail. Those limits answer what an agent may spend. They do not answer who stands behind the agent — or whether the merchant it is paying is genuine.

VeriGuard adds that layer on Concordium testnet. The agent is registered in the Agent Registry with an ERC-8004 Agent Card, its existing EVM key bound to a verified Concordium identity through a CIS-8 dual-key proof, and it carries the Verified by Concordium badge: proof that an accountable person stands behind it, without revealing who. Before the agent signs any x402 payment, VeriGuard checks the counterparty in the same registry — badge present, card hash matching the anchored card, payout address bound to the registered key. A lookalike merchant fails the check and is refused before signing. Passing payments settle over x402 with sponsored fees, inside the vault's limits, and every check, approval, refusal and settlement is replayable from the audit trail and CCDExplorer.

## 5 — Go-live plan (ready to paste)

Go-live: (1) replace the testnet identity with a provider-verified mainnet Concordium identity (mobile wallet flow) and re-register the agent on mainnet — the registry flow is identical; (2) point the counterparty check at mainnet registry records and a production x402 facilitator; (3) first users: agent-commerce services and API sellers who already screen counterparties manually — VeriGuard gives them a machine-checkable "verified only" gate at the moment of payment; (4) apply to the 75M CCD grants programme with live usage from the first integrations, since grants follow real usage rather than pitch quality.

## Links to fill in at submission time

- Public repo: <TBD — https://github.com/fachruz/veriguard once published>
- Demo video: <TBD>
- CCDExplorer/CCDScan (anchoring transaction): https://testnet.ccdscan.io/?dcount=1&dentity=transaction&dhash=cda8635529888db575977a074ae8bf679b97c46a6ad618ded8eb40902aff844c
- VeriGuard registry ID: ccd:4221332d34e1694168c2a0c0b3fd0f27/cis-2:JyP9TyuakujjZQ5iE7KL3 (Agent #2053, account 4hQDWQqYrPMrKPKWUJcsFKD26ua7h2ZePTiirqWwN3Lsk26Ypw)
