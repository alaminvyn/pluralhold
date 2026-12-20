import json

import pytest


CONTRACT = "contracts/plural_hold.py"
GENVM = "v0.6.0-rc14"
CATALOG = [
    ["B", "On-site device troubleshooting", 1],
    ["A", "Remote device troubleshooting", 1],
    ["C", "Equipment recycling", 1],
]
AMBIGUOUS = "Help diagnose a laptop that keeps rebooting. Delivery channel is undecided."
REMOTE = "Remote video call only. No on-site visit."
ONSITE = "An on-site technician should inspect our office desktop."


def address(account):
    return "0x" + account.hex()


def deploy(direct_deploy, catalog=CATALOG, ttl=60, requesters=()):
    return direct_deploy(
        CONTRACT, json.dumps(catalog), ttl, json.dumps(requesters), sdk_version=GENVM,
    )


@pytest.fixture
def app(direct_vm, direct_deploy, direct_alice, direct_bob):
    direct_vm.sender = direct_alice
    direct_vm.check_pickling = True
    direct_vm.warp("2026-12-20T19:00:00Z")
    return deploy(direct_deploy, requesters=(address(direct_bob),))


def mock_payload(vm, value):
    vm.clear_mocks()
    # Direct Mode unwraps the outer JSON string. GenVM parses the inner text.
    vm.mock_llm(r"(?s).*PluralHold service classification v1.*", json.dumps(value))


def classify(vm, *categories):
    mock_payload(vm, json.dumps({"categories": list(categories)}))


def free(app):
    return {row["id"]: row["available"] for row in json.loads(app.inventory())["categories"]}


def sdk_address(owner):
    from genlayer.types import Address

    return Address(owner)


def reservation(app, owner, nonce):
    result = app.reservation(sdk_address(owner), nonce)
    return json.loads(result) if result else None


def last_nonce(app, owner):
    return json.loads(app.requester_status(sdk_address(owner)))["last_nonce"]


def test_ambiguous_hold_narrows_and_released_unit_is_reusable(app, direct_vm, direct_alice):
    classify(direct_vm, "B", "A")
    hold_id = app.reserve(1, AMBIGUOUS)
    assert hold_id == address(direct_alice).lower() + ":1"
    assert free(app) == {"A": 0, "B": 0, "C": 1}
    initial = reservation(app, direct_alice, 1)
    assert initial["categories"] == ["A", "B"] and initial["active"]

    direct_vm.warp("2026-12-20T19:00:15Z")
    classify(direct_vm, "A")
    assert json.loads(app.clarify(1, REMOTE)) == ["A"]
    narrowed = reservation(app, direct_alice, 1)
    assert narrowed["categories"] == ["A"]
    assert narrowed["expires_at"] == initial["expires_at"]
    assert free(app) == {"A": 0, "B": 1, "C": 1}

    classify(direct_vm, "B")
    app.reserve(2, ONSITE)
    assert free(app) == {"A": 0, "B": 0, "C": 1}


def test_capacity_failure_leaves_available_category_unchanged(app, direct_vm, direct_alice):
    classify(direct_vm, "B")
    app.reserve(1, ONSITE)
    before = app.inventory()
    prior = app.reservation(sdk_address(direct_alice), 1)
    classify(direct_vm, "A", "B")
    with direct_vm.expect_revert("CAPACITY_BLOCKED"):
        app.reserve(2, AMBIGUOUS)
    assert app.inventory() == before
    assert free(app) == {"A": 1, "B": 0, "C": 1}
    assert app.reservation(sdk_address(direct_alice), 1) == prior
    assert reservation(app, direct_alice, 2) is None
    assert last_nonce(app, direct_alice) == 1


def test_expiry_releases_capacity_at_deadline_and_never_reuses_nonce(app, direct_vm, direct_alice):
    classify(direct_vm, "A", "B")
    app.reserve(1, AMBIGUOUS)
    direct_vm.warp("2026-12-20T19:00:59Z")
    assert free(app) == {"A": 0, "B": 0, "C": 1}
    direct_vm.warp("2026-12-20T19:01:00Z")
    assert free(app) == {"A": 1, "B": 1, "C": 1}
    assert not reservation(app, direct_alice, 1)["active"]
    with direct_vm.expect_revert("HOLD_EXPIRED"):
        app.clarify(1, REMOTE)
    with direct_vm.expect_revert("HOLD_EXPIRED"):
        app.cancel(1)
    with direct_vm.expect_revert("INVALID_OR_REPLAYED_NONCE"):
        app.reserve(1, AMBIGUOUS)
    app.reserve(2, AMBIGUOUS)
    assert reservation(app, direct_alice, 1) is None
    assert reservation(app, direct_alice, 2)["active"]


def test_authorization_and_owner_scoped_cancellation(app, direct_vm, direct_alice,
                                                       direct_bob, direct_charlie):
    classify(direct_vm, "A", "B")
    app.reserve(1, AMBIGUOUS)
    with direct_vm.prank(direct_charlie):
        with direct_vm.expect_revert("REQUESTER_NOT_AUTHORIZED"):
            app.reserve(1, ONSITE)
    with direct_vm.prank(direct_bob):
        with direct_vm.expect_revert("HOLD_NOT_FOUND"):
            app.clarify(1, REMOTE)
        with direct_vm.expect_revert("HOLD_NOT_FOUND"):
            app.cancel(1)
    assert reservation(app, direct_alice, 1)["active"]
    app.cancel(1)
    assert reservation(app, direct_alice, 1) is None
    assert free(app) == {"A": 1, "B": 1, "C": 1}
    with direct_vm.expect_revert("INVALID_OR_REPLAYED_NONCE"):
        app.reserve(1, AMBIGUOUS)


def test_rejects_duplicate_active_request_with_fresh_nonce(app, direct_vm, direct_alice):
    classify(direct_vm, "A", "B")
    app.reserve(1, AMBIGUOUS)
    with direct_vm.expect_revert("DUPLICATE_ACTIVE_REQUEST"):
        app.reserve(2, "  " + AMBIGUOUS.upper().replace(" ", "  "))
    assert last_nonce(app, direct_alice) == 1


@pytest.mark.parametrize("categories,error", [
    (["A", "C"], "CATEGORY_EXPANSION"),
    (["C"], "CATEGORY_EXPANSION"),
    (["B", "A"], "CLARIFICATION_DID_NOT_NARROW"),
    ([], "NO_PLAUSIBLE_CATEGORIES"),
])
def test_failed_clarification_preserves_hold(app, direct_vm, direct_alice, categories, error):
    classify(direct_vm, "A", "B")
    app.reserve(1, AMBIGUOUS)
    prior = app.reservation(sdk_address(direct_alice), 1)
    classify(direct_vm, *categories)
    with direct_vm.expect_revert(error):
        app.clarify(1, REMOTE)
    assert app.reservation(sdk_address(direct_alice), 1) == prior
    assert free(app) == {"A": 0, "B": 0, "C": 1}


@pytest.mark.parametrize("payload,error", [
    ("invalid JSON", "invalid nondeterministic response"),
    ('["A"]', "INVALID_MODEL_RESPONSE"),
    ('{"categories":["A"],"capacity":99}', "INVALID_MODEL_RESPONSE"),
    ('{"categories":"A"}', "INVALID_CATEGORY_SET"),
    ('{"categories":["A","A"]}', "INVALID_CATEGORY_SET"),
    ('{"categories":["UNKNOWN"]}', "INVALID_CATEGORY_SET"),
    ('{"categories":[true]}', "INVALID_CATEGORY_SET"),
    ('{"categories":[]}', "NO_PLAUSIBLE_CATEGORIES"),
])
def test_invalid_model_result_leaves_no_hold(app, direct_vm, direct_alice, payload, error):
    mock_payload(direct_vm, payload)
    with direct_vm.expect_revert(error):
        app.reserve(1, AMBIGUOUS)
    assert free(app) == {"A": 1, "B": 1, "C": 1}
    assert last_nonce(app, direct_alice) == 0
    assert reservation(app, direct_alice, 1) is None


def test_validator_reruns_and_compares_canonical_sets(app, direct_vm):
    classify(direct_vm, "B", "A")
    app.reserve(1, AMBIGUOUS)
    classify(direct_vm, "A", "B")
    assert direct_vm.run_validator()
    classify(direct_vm, "B")
    assert not direct_vm.run_validator()
    classify(direct_vm, "A", "A")
    assert not direct_vm.run_validator()
    classify(direct_vm, "A")
    app.clarify(1, REMOTE)
    assert direct_vm.run_validator()
    classify(direct_vm, "B")
    assert not direct_vm.run_validator()


@pytest.mark.parametrize("catalog,ttl,error", [
    ([], 60, "INVALID_CATALOG"),
    ([["A", "Remote", 0]], 60, "INVALID_CAPACITY"),
    ([["A", "Remote", True]], 60, "INVALID_CAPACITY"),
    ([["A", "Remote", 32], ["B", "On-site", 1]], 60, "INVALID_TOTAL_CAPACITY"),
    ([["A", "Remote", 1], ["A", "Other", 1]], 60, "INVALID_CATEGORY_ID"),
    (CATALOG, 59, "INVALID_TTL"),
    (CATALOG, 86401, "INVALID_TTL"),
])
def test_constructor_bounds(direct_vm, direct_deploy, catalog, ttl, error):
    with direct_vm.expect_revert(error):
        deploy(direct_deploy, catalog, ttl)
