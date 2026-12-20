# Final verification report

**Verdict: PASS for the completed Studionet demonstration and publication candidate.** Three transactions finalized successfully on stable Studionet, chain 61999. The capacity-blocked attempt was verified by read-only simulation. The original four-transaction target is partial because the fee estimator declined to quote the deliberately reverting call.

[Public Studionet contract](https://explorer-studio.genlayer.com/address/0xc39e6d7FC813ab7Fe758510F776ed2110F2EEa69) · [Machine-readable audit](../evidence/studionet/final-audit.json)

## Finalized transactions

| Transaction | Execution | Semantic outcome and finalized readback |
| --- | --- | --- |
| [Deploy](https://explorer-studio.genlayer.com/tx/0x0715b41695953becbd10fee2ee506f6ea12d58403d0604a3045745d133fd7b18) | `FINALIZED / FINISHED_WITH_RETURN` | Exact deployment source matched. A=1 and B=1 available. |
| [Reserve](https://explorer-studio.genlayer.com/tx/0x148f8342dd01629a29bd9a1551aaee5e546a7ea480746b1363d1064e7c623d10) | `FINALIZED / FINISHED_WITH_RETURN` | Nonce 1 held A and B. A=0 and B=0 available. |
| [Clarify](https://explorer-studio.genlayer.com/tx/0xfcfb2dc429c217f79a562bfc884bcb951b72c34475fcb5b71991cf5c39d658b6) | `FINALIZED / FINISHED_WITH_RETURN` | Nonce 1 held A. A=0 and B=1 available. The original expiry was preserved. |

The audit re-read all three protocol records and successful EVM envelopes, verified the wallet and exact application arguments, and checked the public contract and transaction Explorer links. Gross fees totaled **0.000284077800007764 test GEN** before refunds. [Deployment evidence](../evidence/studionet/deploy.json) · [Reservation evidence](../evidence/studionet/reserve.json) · [Clarification evidence](../evidence/studionet/clarify.json)

For both semantic operations, the protocol recorded `MAJORITY_AGREE` with three agree votes and two idle slots. The leader’s recorded equivalence output decoded to `["A","B"]` for reservation and `["A"]` for clarification. The source requires each participating validator to classify independently and compare canonical sets. Direct Mode replay shows agreement on reordered equal sets and rejection on disagreement. This evidence describes hosted Studio consensus on chain 61999.

The final audit read back the requested hold and inventory from finalized state. The snapshot shows an active hold on A and no reservation under nonce 2. The hold expires at **14:48:01 UTC on 20 December 2026**, when A becomes available without another transaction.

## Capacity-blocked simulation

The exact nonce-2 reserve call was simulated against the finalized reservation state. Its semantic output decoded to `["A","B"]`, then GenVM returned `CAPACITY_BLOCKED`. The initial and subsequent finalized reads agree on inventory, the nonce-1 hold, and committed nonce 1. The estimator rejected the call and issued no quote. No wallet transaction, finalized receipt, or Explorer transaction link exists for this simulation. [Negative-test evidence](../evidence/studionet/blocked-simulation.json)

## Source and local verification

The source in the finalized deployment record and the source embedded in the encoded deployment payload both matched the workspace bytes. SHA-256 `473598c8f67e50b61d0573a0b0d1d01e5a2a8ed2d1350789186e8ceaa36f5fed`.

The pinned GenVM v0.4.0 runner accepted the source on Studionet. Local GenVM lint and validation passed, and **25 Direct Mode tests passed**. The local failure test proves a reservation cannot partially take a unit from an available category when another selected category is full. [Local verification](../evidence/local/verification.txt) · [Studionet preflight](../evidence/studionet/preflight.json) · [Pinned dependencies](../requirements-lock.txt)

## Publication readiness

The release candidate uses an explicit file allowlist and includes the contract, tests, read-only tooling, MIT license, documentation, and evidence checksums. Its evidence contains public test-wallet identifiers, fictional request text, source fingerprints, quotes, and transaction references. The package excludes the virtual environment, caches, localhost wallet review files, review tokens, raw RPC dumps, environment and key files, and wallet storage. [Evidence checksums](../evidence/manifest.sha256)

Publication requires separate owner approval.
