# Studionet reviewer guide

PluralHold reserves capacity across every plausible category until an authorized requester narrows the hold, cancels it, or the lease expires. The recorded demo used stable Studionet, chain **61999**, at `https://studio.genlayer.com/api`. Studionet uses hosted Studio consensus simulation. The test wallet signed the three application transactions manually.

[Public contract](https://explorer-studio.genlayer.com/address/0xc39e6d7FC813ab7Fe758510F776ed2110F2EEa69) · [Verification report](verification.md) · [Final audit record](../evidence/studionet/final-audit.json)

## Follow the recorded sequence

| Action | Evidence | Available A / B at capture |
| --- | --- | --- |
| Deploy the frozen two-category catalog | [Finalized deployment](https://explorer-studio.genlayer.com/tx/0x0715b41695953becbd10fee2ee506f6ea12d58403d0604a3045745d133fd7b18) | 1 / 1 |
| Reserve an ambiguous laptop troubleshooting request under nonce 1 | [Finalized reservation](https://explorer-studio.genlayer.com/tx/0x148f8342dd01629a29bd9a1551aaee5e546a7ea480746b1363d1064e7c623d10) | 0 / 0 |
| Try to reserve both categories with nonce 2 while inventory is full | [Read-only simulation](../evidence/studionet/blocked-simulation.json) | 0 / 0 before and after |
| Clarify nonce 1 to remote video troubleshooting only | [Finalized clarification](https://explorer-studio.genlayer.com/tx/0xfcfb2dc429c217f79a562bfc884bcb951b72c34475fcb5b71991cf5c39d658b6) | 0 / 1 |

On each transaction page, check finalization and GenVM execution separately. The saved audit decodes the semantic return from the leader’s published equivalence output and records the consensus vote counts. The reserve result was `[A, B]` and the clarification result was `[A]`. The deployment transaction carries the constructor arguments and the exact source bytes. The report includes their matching SHA-256 digest.

The simulator returned a GenVM `CAPACITY_BLOCKED` error for the third action, and the fee estimator declined to issue a quote. There is no transaction hash for that action. Both finalized reads agree with the reservation snapshot, and nonce 2 remains absent. The local tests separately exercise the case where A is available but B is full, confirming the revert leaves A untouched.

Use the saved readbacks for historical availability. After the lease deadline at **14:48:01 UTC on 20 December 2026**, A becomes available without another transaction. The expiry in the reservation and clarification evidence is identical.

## Reproduce the local checks

From the repository root, use Python 3.12 and the pinned dependencies in the [README](../README.md). Run GenVM lint and Direct Mode. The tests mock classifier results and independently replay the validator closure with matching, conflicting and malformed outputs.

## Review any later transaction

Only open a wallet signing flow after owner authorization. Select stable Studionet (61999) and the established test account. The read-only helper in [scripts/studionet.py](../scripts/studionet.py) checks the chain, finalized source and required state before generating a simulation-based quote. Confirm the wallet’s displayed recipient, transaction value, and total cost against the fresh quote. If fee estimation rejects a write, preserve its error evidence and stop that signing step. Keep all signing credentials in the wallet.
