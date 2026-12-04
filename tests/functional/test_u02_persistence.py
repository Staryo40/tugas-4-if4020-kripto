"""U02: restart client and server, re-import the old keys, and still decrypt balance and history."""

from __future__ import annotations

from decimal import Decimal

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


def test_u02_key_and_session_persistence(system, record) -> None:
    first_device = system.device("first")
    first_device.generate_keys("alice", "balanced")
    first_device.activate("alice")
    first_device.topup("alice", 100_000)
    first_device.transact("alice", "product-1", "both-10-500", 2)
    public_key_before = first_device.keys.public_artifacts("alice").public_key_b64
    bundle = first_device.keys.export_zip("alice")

    # a fresh device folder stands in for a closed and reopened client
    system.restart_server()
    second_device = system.device("second")
    assert not second_device.keys.exists("alice")
    second_device.keys.import_zip(bundle)

    balance = second_device.check_balance("alice")["balance"]
    history = second_device.history("alice")["transactions"]
    public_key_after = second_device.keys.public_artifacts("alice").public_key_b64

    expected_balance = Decimal(100_000) - (Decimal(12_500) * 2 * Decimal("0.9") - 500)
    record(
        "U02",
        input={"user_id": "alice", "profile": "balanced", "topup": 100_000,
               "purchase": {"product": "product-1", "discount": "both-10-500", "quantity": 2}},
        steps=[
            "Activate, top up and buy on device 1",
            "Export the key bundle",
            "Restart the server on the same data folder",
            "Import the bundle on a fresh device 2 (no new key generation)",
            "CheckBalance and GetTransact on device 2",
        ],
        expected={"balance": str(expected_balance), "history_length": 1,
                  "same_public_key": True},
        actual={
            "balance_raw": balance["raw"],
            "history": [
                {k: item[k] for k in ("transaction_id", "product_id", "discount_code", "quantity", "metadata_raw")}
                | {"bill_raw": item["bill"]["raw"]}
                for item in history
            ],
            "same_public_key": public_key_before == public_key_after,
        },
    )

    assert public_key_before == public_key_after
    assert balance["raw"] == pytest.approx(float(expected_balance), abs=MONEY_ABSOLUTE_TOLERANCE)
    assert len(history) == 1
    assert history[0]["product_id"] == "product-1"
    assert history[0]["discount_code"] == "both-10-500"
    assert history[0]["quantity"] == pytest.approx(2.0, abs=1e-3)
    assert history[0]["ids_reliable"]
