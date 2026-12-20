"""Read-only Studionet preflight, unsigned transaction preparation, and evidence."""

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

import rlp

from genlayer_py.abi import calldata
from genlayer_py.abi.transactions import serialize
from genlayer_py.chains import studionet
from genlayer_py.consensus.consensus_main.encoder import (
    encode_add_transaction_data,
    encode_tx_data_call,
    encode_tx_data_deploy,
)
from genlayer_py.contracts.utils import make_calldata_object
from genlayer_py.types import CalldataAddress
from web3 import Web3


RPC = "https://studio.genlayer.com/api"
EXPLORER = "https://explorer-studio.genlayer.com"
CHAIN_ID = 61999
WALLET = "0xf6dBF59cCaA56D044c3e7Bb72a136B96C277d52B"
ZERO = "0x" + "0" * 40
CONSENSUS = studionet.consensus_main_contract["address"]
SOURCE = Path(__file__).resolve().parents[1] / "contracts" / "plural_hold.py"
CATALOG = [
    ["A", "Remote laptop troubleshooting by video call", 1],
    ["B", "On-site laptop troubleshooting by a visiting technician", 1],
]
LEASE_SECONDS = 3600
DEMO = {
    "deploy": (None, [json.dumps(CATALOG, separators=(",", ":")), LEASE_SECONDS, "[]"]),
    "reserve": ("reserve", [
        1, "A laptop keeps rebooting. I need troubleshooting and could use either "
        "a remote video call or an on-site technician.",
    ]),
    "blocked": ("reserve", [
        2, "Another laptop overheats. I need troubleshooting and could use either "
        "a remote video call or an on-site technician.",
    ]),
    "clarify": ("clarify", [1, "For the rebooting laptop, use a remote video call only."]),
}
AFTER = {
    "deploy": ({"A": 1, "B": 1}, 0, None),
    "reserve": ({"A": 0, "B": 0}, 1, ["A", "B"]),
    "blocked": ({"A": 0, "B": 0}, 1, ["A", "B"]),
    "clarify": ({"A": 0, "B": 1}, 1, ["A"]),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def curl(*args):
    return subprocess.run(
        ["curl", "--fail", "--silent", "--show-error", "--max-time", "60", *args],
        check=True, capture_output=True, text=True,
    ).stdout


def rpc(method, params):
    packet = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    for delay in (1, 2, 4, 8, None):
        result = json.loads(curl("-H", "Content-Type: application/json", "--data-binary", packet, RPC))
        if "error" not in result:
            return result["result"]
        message = result["error"]["message"]
        if delay is None or not any(marker in message.lower() for marker in (
            "server busy", "rate limit", "retry later",
        )):
            raise ValueError(f"{method}: {message[:300]}")
        time.sleep(delay)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def source_hash():
    return hashlib.sha256(SOURCE.read_bytes()).hexdigest()


def check_chain():
    require(studionet.id == CHAIN_ID, "The installed SDK preset has the wrong chain ID.")
    require(int(rpc("eth_chainId", []), 16) == CHAIN_ID, "RPC is on the wrong chain.")


def explorer(path="/"):
    code = curl("-L", "-o", "/dev/null", "-w", "%{http_code}", EXPLORER + path)
    require(code == "200", f"Explorer returned HTTP {code} for {path}.")
    return EXPLORER + path


def view(address, method, args):
    encoded_call = calldata.encode(make_calldata_object(method=method, args=args))
    raw = rpc("gen_call", [{
        "type": "read", "from": WALLET, "to": address,
        "data": serialize([encoded_call, b"\x00"]),
        "status": "finalized", "transaction_hash_variant": "latest-final",
    }])
    value = calldata.decode(bytes.fromhex(raw.removeprefix("0x")))
    return json.loads(value) if value else None


def readback(address, expected_step):
    wallet_arg = CalldataAddress(WALLET)
    inventory = view(address, "inventory", [])
    requester = view(address, "requester_status", [wallet_arg])
    first = view(address, "reservation", [wallet_arg, 1])
    second = view(address, "reservation", [wallet_arg, 2])
    availability = {row["id"]: row["available"] for row in inventory["categories"]}
    capacities = [[row["id"], row["service"], row["capacity"]] for row in inventory["categories"]]
    expected_availability, expected_nonce, expected_categories = AFTER[expected_step]
    require(capacities == CATALOG and inventory["ttl_seconds"] == LEASE_SECONDS,
            "Finalized catalog or TTL differs from the review plan.")
    require(availability == expected_availability, f"Unexpected availability: {availability}")
    require(requester == {"authorized": True, "last_nonce": expected_nonce},
            f"Unexpected requester state: {requester}")
    require(second is None, "The second reservation unexpectedly exists.")
    if expected_categories is None:
        require(first is None, "The first reservation unexpectedly exists.")
    else:
        require(first is not None and first["active"] and first["categories"] == expected_categories,
                f"Unexpected first reservation: {first}")
    return {"inventory": inventory, "requester": requester, "nonce_1": first, "nonce_2": second}


def execution_error(receipt):
    # Studio stores the GenVM return or error as a tagged, base64 byte string.
    value = receipt.get("result")
    payload = base64.b64decode(value, validate=True)[1:] if isinstance(value, str) else b""
    details = receipt.get("genvm_result") or {}
    return " ".join([payload.decode("utf-8", errors="replace"), str(details.get("raw_error")),
                     str(details.get("error_description"))])


def require_execution(receipt, step):
    result = receipt.get("execution_result")
    if step == "blocked":
        require(result == "ERROR" and "CAPACITY_BLOCKED" in execution_error(receipt),
                "Expected a GenVM CAPACITY_BLOCKED revert.")
    else:
        require(result == "SUCCESS", f"GenVM execution did not succeed for {step}: {result}")


def quote(step, address):
    method, args = DEMO[step]
    if step == "deploy":
        payload = encode_tx_data_deploy(SOURCE.read_bytes(), False, args)
    else:
        payload = encode_tx_data_call(method, False, args)
    estimate = rpc("sim_estimateTransactionFees", [{
        "type": "deploy" if step == "deploy" else "write",
        "from": WALLET, "to": address, "data": payload,
        "transaction_hash_variant": "latest-final",
    }])
    receipt = estimate["receipt"]
    require_execution(receipt, step)
    preset = estimate["recommendedPreset"]
    require(preset["source"] == "simulation" and int(preset["feeValue"]) > 0,
            "Studio returned no positive simulation-based fee preset.")
    require(not preset["messageAllocations"], "Unexpected cross-contract message allocation.")
    return payload, {
        "distribution": preset["distribution"], "feeValue": int(preset["feeValue"]),
    }, receipt


def deployment_source(record, address):
    require(record and record["status"] == "FINALIZED"
            and record["txExecutionResultName"] == "FINISHED_WITH_RETURN",
            "Deployment is missing, unfinalized, or failed.")
    require(record["recipient"].lower() == address.lower()
            and record["from_address"].lower() == WALLET.lower(),
            "Deployment address or wallet differs from the review plan.")
    deployed = base64.b64decode(record["data"]["contract_code"], validate=True)
    require(deployed == SOURCE.read_bytes(), "Finalized deployment source differs.")
    return hashlib.sha256(deployed).hexdigest()


def prepare(step, address=ZERO, deployment_hash=None):
    before = None
    if step != "deploy":
        deployment_source(rpc("eth_getTransactionByHash", [deployment_hash]), address)
        previous = {"reserve": "deploy", "blocked": "reserve", "clarify": "blocked"}[step]
        before = readback(address, previous)
        first = before["nonce_1"]
        if first:
            require(first["expires_at"] - int(time.time()) >= 180,
                    "Less than three minutes remain in the hold. Stop for owner review.")

    payload, fees, receipt = quote(step, address)
    valid_until = int(time.time()) + 300
    calldata_hex = encode_add_transaction_data(
        sender_address=WALLET, recipient_address=address,
        num_of_initial_validators=studionet.default_number_of_initial_validators,
        max_rotations=studionet.default_consensus_max_rotations,
        tx_data=payload, valid_until=valid_until, fees=fees, fee_aware=True,
    )
    tx = {
        "from": WALLET, "to": CONSENSUS, "data": calldata_hex, "chainId": hex(CHAIN_ID),
        "value": hex(fees["feeValue"]), "type": "0x0", "gasPrice": rpc("eth_gasPrice", []),
    }
    gas = int(rpc("eth_estimateGas", [tx]), 16)
    require(gas > 0, "RPC returned no usable envelope gas estimate.")
    tx["gas"] = hex((gas * 120 + 99) // 100)
    balance = int(rpc("eth_getBalance", [WALLET, "latest"]), 16)
    max_gross = fees["feeValue"] + int(tx["gas"], 16) * int(tx["gasPrice"], 16)
    require(balance >= max_gross, "The wallet balance is below the estimated gross ceiling.")
    return {
        "step": step, "checked_at_utc": timestamp(), "chain_id": CHAIN_ID, "rpc": RPC,
        "source_sha256": source_hash(), "application_recipient": address,
        "method": DEMO[step][0], "args": DEMO[step][1], "wallet_balance_wei": str(balance),
        "protocol_deposit_wei": str(fees["feeValue"]), "estimated_gross_max_wei": str(max_gross),
        "valid_until": valid_until, "simulation_execution": receipt["execution_result"],
        "expected_revert": "CAPACITY_BLOCKED" if step == "blocked" else None,
        "fees": fees, "before": before, "transaction": tx,
    }


def verify(step, tx_hash, address):
    require(re.fullmatch(r"0x[0-9a-fA-F]{64}", tx_hash), "Invalid transaction hash.")
    record = rpc("eth_getTransactionByHash", [tx_hash])
    require(record and record["status"] == "FINALIZED", "Transaction has not finalized.")
    envelope = rpc("eth_getTransactionReceipt", [tx_hash])
    require(envelope and int(envelope["status"], 16) == 1, "EVM submission failed.")
    require(record["from_address"].lower() == WALLET.lower()
            and envelope["from"].lower() == WALLET.lower()
            and envelope["to"].lower() == CONSENSUS.lower(), "Unexpected wallet or EVM recipient.")
    require(not record["leader_only"] and record["result_name"] == "MAJORITY_AGREE",
            "The finalized transaction did not record validator agreement.")
    receipt = record["consensus_data"]["leader_receipt"][0]
    require_execution(receipt, step)
    method, args = DEMO[step]
    data = record["data"]
    expected_calldata = calldata.encode(make_calldata_object(method=method, args=args))
    require(base64.b64decode(data["calldata"], validate=True) == expected_calldata,
            "Finalized method or arguments differ from the planned transaction.")
    execution_name = record["txExecutionResultName"]
    expected_execution = "FINISHED_WITH_ERROR" if step == "blocked" else "FINISHED_WITH_RETURN"
    require(execution_name == expected_execution,
            f"Expected {expected_execution}, observed {execution_name}.")

    deployed_source_sha256 = None
    if step == "deploy":
        address = Web3.to_checksum_address(record["recipient"])
        require(address != ZERO, "Deployment returned no contract address.")
        deployed_source_sha256 = deployment_source(record, address)
        # SDK generations encode false as either an empty RLP byte string or zero.
        encoded = rlp.decode(bytes.fromhex(record["tx_data"].removeprefix("0x")))
        require(len(encoded) == 3 and encoded[:2] == [SOURCE.read_bytes(), expected_calldata]
                and encoded[2] in (b"", b"\x00"),
                "Encoded finalized deployment does not match the reviewed payload.")
    else:
        require(address.lower() == record["recipient"].lower(), "Wrong application recipient.")

    return {
        "step": step, "checked_at_utc": timestamp(), "network": "Studionet", "chain_id": CHAIN_ID,
        "address": address, "evm_hash": envelope["transactionHash"], "protocol_id": record["tx_id"],
        "explorer_transaction": explorer("/tx/" + tx_hash),
        "explorer_contract": explorer("/address/" + address),
        "status": record["status"], "consensus_result": record["result_name"],
        "execution_result": execution_name, "genvm_execution": receipt["execution_result"],
        "expected_revert": "CAPACITY_BLOCKED" if step == "blocked" else None,
        "sender": record["from_address"], "method": method, "args": args,
        "protocol_fee_paid_wei": str(data["fee_value"]),
        "evm_gas_used": int(envelope["gasUsed"], 16),
        "evm_effective_gas_price_wei": int(envelope["effectiveGasPrice"], 16),
        "source_sha256": source_hash(), "deployed_source_sha256": deployed_source_sha256,
        "finalized_readback": readback(address, step),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "prepare", "verify"))
    parser.add_argument("--step", default="deploy", choices=DEMO)
    parser.add_argument("--address", type=Web3.to_checksum_address)
    parser.add_argument("--hash")
    parser.add_argument("--deployment-hash")
    args = parser.parse_args()
    if args.action != "preflight" and args.step != "deploy" and not args.address:
        parser.error("--address is required for writes")
    if (args.action == "prepare" and args.step != "deploy"
            and not re.fullmatch(r"0x[0-9a-fA-F]{64}", args.deployment_hash or "")):
        parser.error("--deployment-hash is required for writes")
    if args.action == "verify" and not args.hash:
        parser.error("--hash is required for verification")
    check_chain()
    if args.action == "preflight":
        schema = rpc("gen_getContractSchemaForCode", ["0x" + SOURCE.read_bytes().hex()])
        result = prepare("deploy")
        result.pop("transaction")
        result["schema"] = schema
        result["explorer"] = explorer()
        result["scope"] = "Read-only deployment simulation. No signed submission."
    elif args.action == "prepare":
        result = prepare(args.step, args.address or ZERO, args.deployment_hash)
    else:
        result = verify(args.step, args.hash, args.address)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Studionet check stopped: {exc}") from exc
