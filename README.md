# PluralHold

PluralHold is a standalone GenLayer Intelligent Contract that reserves service capacity while a request is ambiguous. The leader proposes every catalog category that plausibly fits. Validators independently classify the same evidence and compare canonical ID sets. Deterministic logic holds one unit in each agreed category in a single state transition. A later clarification can release capacity by narrowing the hold.

## Project files

[Source](contracts/plural_hold.py) · [Reviewer guide](docs/reviewer-guide.md) · [Verification](docs/verification.md) · [Submission draft](docs/submission-draft.md)

## Verified Studionet demo

Three transactions finalized successfully on stable Studionet (chain 61999). Deployment initialized A=1 and B=1. An ambiguous request reserved both categories, and clarification kept A while releasing B. The finalized readback immediately after clarification showed A=0 and B=1 available. The hold retained its original one-hour expiry.

The capacity-blocked call ran as a read-only simulation against finalized state. GenVM returned `CAPACITY_BLOCKED`, the fee estimator issued no quote, and finalized state was identical before and after. See the [public contract](https://explorer-studio.genlayer.com/address/0xc39e6d7FC813ab7Fe758510F776ed2110F2EEa69) and [verification report](docs/verification.md).

## Contract interface

The constructor freezes the catalog, lease duration and requester roster. It accepts one to eight distinct category triples `[id, service description, positive capacity]`, with total capacity at most 32. Lease duration is 60 to 86,400 seconds. The deployer and up to seven additional immutable requester addresses can reserve. Each address starts at nonce 1.

| Method | Behavior |
| --- | --- |
| `reserve(nonce, request)` | Requires the next nonce and a distinct active request for the caller. Checks every selected category before any storage change. A rejected call leaves capacity and the nonce untouched. |
| `clarify(nonce, clarification)` | The requester can narrow an active hold to a strict nonempty subset. It retains the original expiry. |
| `cancel(nonce)` | The requester releases every category in an active hold. The nonce stays consumed. |
| `inventory()` | Returns JSON containing the catalog, currently available units and lease duration. |
| `requester_status(address)` | Returns JSON with authorization and the last successfully reserved nonce. |
| `reservation(address, nonce)` | Returns JSON with current category IDs, expiry and active status, or an empty string for an absent record. |

Expiry is effective at the transaction timestamp reaching the deadline. Expired holds immediately stop consuming capacity in reads and writes. A subsequent successful reservation prunes their records. Released and expired reservation history can be reconstructed from transactions and receipts. Case and whitespace normalization catch repeated active text per requester. A successfully used nonce remains consumed after clarification, cancellation or expiry.

The model receives bounded, JSON-encoded input. Catalog membership, requester authority, capacity, expiry, replay protection and subset checks stay in deterministic code. Strict set agreement can reduce liveness on borderline inputs. Transactions and model inputs can be visible to network participants, so use fictional or public service descriptions.

## Local verification

Use Python 3.12 and the pinned GenVM manager release `v0.6.0-rc14`. A compatible cached bundle is reused automatically.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
GENVM_VERSION=v0.6.0-rc14 .venv/bin/genvm-lint check contracts/plural_hold.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 GENVM_VERSION=v0.6.0-rc14 \
  .venv/bin/python -m pytest -p gltest_direct tests/direct -q
```

Direct Mode mocks model responses and replays the validator closure independently. Transaction-level verification runs on stable Studionet, GenLayer’s hosted simulated consensus environment, using the official RPC and Explorer for chain 61999.

[MIT License](LICENSE)
