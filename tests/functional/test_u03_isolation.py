"""U03: two accounts with different keys stay separate."""

from __future__ import annotations

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


def test_u03_isolation_between_users(system, record) -> None:
    alice = system.device("alice")
    bob = system.device("bob")
    alice.generate_keys("alice", "balanced")
    bob.generate_keys("bob", "balanced")
    alice.activate("alice")
    bob.activate("bob")

    alice.topup("alice", 50_000)
    bob.topup("bob", 1_234.5)
    alice.transact("alice", "product-2", "percent-20", 3)

    alice_balance = alice.check_balance("alice")["balance"]["raw"]
    bob_balance = bob.check_balance("bob")["balance"]["raw"]
    bob_history = bob.history("bob")["transactions"]

    # bob's secret key applied to alice's stored balance ciphertext
    alice_ct = system.server.get("/api/balance/alice").get_json()["balance_ct_b64"]
    bob_engine = bob.keys.load("bob")
    cross_decrypt = float(bob_engine.decrypt(bob_engine.deserialize_ciphertext(alice_ct))[0])

    expected_alice = 50_000 - 7_000 * 3 * 0.8
    record(
        "U03",
        input={"alice": {"topup": 50_000, "purchase": "product-2 x3 percent-20"},
               "bob": {"topup": 1_234.5}},
        steps=[
            "Generate separate keys for alice and bob and activate both",
            "Top up both accounts and buy on alice only",
            "Check both balances and bob's history",
            "Decrypt alice's balance ciphertext with bob's secret key",
        ],
        expected={"alice": expected_alice, "bob": 1_234.5, "bob_history": 0,
                  "cross_decrypt": "not close to alice's balance"},
        actual={"alice_raw": alice_balance, "bob_raw": bob_balance,
                "bob_history": len(bob_history), "cross_decrypt_raw": cross_decrypt},
    )

    assert alice_balance == pytest.approx(expected_alice, abs=MONEY_ABSOLUTE_TOLERANCE)
    assert bob_balance == pytest.approx(1_234.5, abs=MONEY_ABSOLUTE_TOLERANCE)
    assert bob_history == []
    assert abs(cross_decrypt - expected_alice) > 1.0
