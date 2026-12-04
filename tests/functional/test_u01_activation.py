"""U01: activate with an encrypted zero, then CheckBalance decrypts to about zero."""

from __future__ import annotations

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


@pytest.mark.parametrize("profile", ["balanced", "deeper"])
def test_u01_activation_and_initial_balance(system, record, profile) -> None:
    client = system.device("alice")
    client.generate_keys("alice", profile)
    activation = client.activate("alice")
    balance = client.check_balance("alice")["balance"]

    passed = (
        abs(activation["balance"]["raw"]) <= MONEY_ABSOLUTE_TOLERANCE
        and abs(balance["raw"]) <= MONEY_ABSOLUTE_TOLERANCE
    )
    record(
        f"U01-{profile}",
        input={"user_id": "alice", "profile": profile, "initial_balance": 0},
        steps=[
            "Generate sk, pk and rk on the client",
            "Encrypt 0 and call Activate",
            "Call CheckBalance and decrypt on the client",
        ],
        expected=f"|balance| <= {MONEY_ABSOLUTE_TOLERANCE}",
        actual={
            "activation_raw": activation["balance"]["raw"],
            "check_balance_raw": balance["raw"],
            "activate_request": activation["request"],
        },
        passed=passed,
    )
    assert activation["status"] == "activated"
    assert passed
