"""U06: a bill above the balance still goes through and the client sees a negative balance."""

from __future__ import annotations

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


def test_u06_insufficient_balance(system, record) -> None:
    device = system.device("first")
    device.generate_keys("alice", "balanced")
    device.activate("alice")
    device.topup("alice", 5_000)

    # beras-pandan-wangi costs 82,500, far above the 5,000 balance
    response = device.transact("alice", "beras-pandan-wangi", None, 1)
    balance = device.check_balance("alice")["balance"]
    history = device.history("alice")["transactions"]

    record(
        "U06",
        input={"user_id": "alice", "profile": "balanced", "topup": 5_000,
               "purchase": {"product": "beras-pandan-wangi", "discount": None, "quantity": 1}},
        steps=["Activate and top up 5,000", "Buy an item costing 82,500",
               "CheckBalance and GetTransact"],
        expected={"bill": 82_500, "balance": -77_500, "client_flags_negative": True,
                  "history_length": 1},
        actual={"bill_raw": response["bill"]["raw"], "balance_raw": balance["raw"],
                "client_flags_negative": balance["negative"], "history_length": len(history)},
    )

    assert response["bill"]["raw"] == pytest.approx(82_500, abs=MONEY_ABSOLUTE_TOLERANCE)
    assert balance["raw"] == pytest.approx(-77_500, abs=MONEY_ABSOLUTE_TOLERANCE)
    assert balance["negative"] and response["balance"]["negative"]
    assert len(history) == 1
