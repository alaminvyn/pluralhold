PluralHold is a standalone GenLayer Intelligent Contract for reserving service capacity under ambiguous requests. The leader and validators independently classify the same request, compare canonical category sets, and reserve one unit in each agreed category only if every category has room. An authorized clarification narrows the hold and releases unused capacity. Fixed leases, cancellation, and sender-scoped nonces protect inventory.

On stable Studionet, the deployment, ambiguous A+B reservation, and clarification to A all finalized. A separate read-only simulation returned CAPACITY_BLOCKED with inventory unchanged. Clarification released B and kept the original deadline. Direct Mode passed 25 tests.

Contract: https://explorer-studio.genlayer.com/address/0xc39e6d7FC813ab7Fe758510F776ed2110F2EEa69
