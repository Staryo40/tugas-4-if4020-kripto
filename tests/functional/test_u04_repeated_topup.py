"""U04: repeated whole and decimal top-ups compared with an exact decimal sum."""

from __future__ import annotations

from decimal import Decimal

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


AMOUNTS = ["10000", "250.75", "0.25", "5000", "1234.56", "99999.99"]


@pytest.mark.parametrize("profile", ["balanced", "deeper"])
def test_u04_repeated_topup(system, record, profile) -> None:
    device = system.device("first")
    device.generate_keys("alice", profile)
    device.activate("alice")

    reference = Decimal(0)
    steps = []
    for amount in AMOUNTS:
        reference += Decimal(amount)
        raw = device.topup("alice", amount)["balance"]["raw"]
        steps.append({"amount": amount, "reference": str(reference), "decrypted_raw": raw,
                      "absolute_error": abs(float(reference) - raw)})
    final_raw = device.check_balance("alice")["balance"]["raw"]

    record(
        f"U04-{profile}",
        input={"user_id": "alice", "profile": profile, "topups": AMOUNTS},
        steps=["Activate with an encrypted zero balance",
               "Top up each amount in order and decrypt the returned balance",
               "CheckBalance after the last top-up"],
        expected={"final_balance": str(reference), "tolerance": MONEY_ABSOLUTE_TOLERANCE},
        actual={"per_topup": steps, "final_balance_raw": final_raw},
    )

    assert all(step["absolute_error"] <= MONEY_ABSOLUTE_TOLERANCE for step in steps)
    assert final_raw == pytest.approx(float(reference), abs=MONEY_ABSOLUTE_TOLERANCE)
