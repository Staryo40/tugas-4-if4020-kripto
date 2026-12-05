from __future__ import annotations

import pytest

from backend.evaluator import evaluate_bill_batch, evaluate_topup, evaluate_transaction
from shared.crypto import CkksEngine, MONEY_ABSOLUTE_TOLERANCE


def _move_to_server(
    client: CkksEngine, server: CkksEngine, value: float
):
    return server.deserialize_ciphertext(
        client.serialize_ciphertext(client.encrypt(value))
    )


def _move_to_client(
    client: CkksEngine, server: CkksEngine, ciphertext
) -> float:
    restored = client.deserialize_ciphertext(server.serialize_ciphertext(ciphertext))
    return float(client.decrypt(restored)[0])


def test_repeated_whole_and_decimal_topups(
    client_engine: CkksEngine, server_engine: CkksEngine
) -> None:
    balance = _move_to_server(client_engine, server_engine, 0.0)
    for amount in (10_000.0, 250.75, 0.25):
        encrypted_amount = _move_to_server(client_engine, server_engine, amount)
        balance, trace = evaluate_topup(server_engine, balance, encrypted_amount)
        assert trace.states[-1]["label"] == "balance_after_topup"
    assert _move_to_client(client_engine, server_engine, balance) == pytest.approx(
        10_251.0, abs=1e-4
    )


@pytest.mark.parametrize(
    ("percent", "fixed", "expected_bill"),
    [(0.0, 0.0, 25_000.0), (0.1, 0.0, 22_500.0), (0.0, 500.0, 24_500.0), (0.1, 500.0, 22_000.0)],
)
def test_bill_formula_for_all_discount_modes(
    client_engine: CkksEngine,
    server_engine: CkksEngine,
    percent: float,
    fixed: float,
    expected_bill: float,
) -> None:
    result = evaluate_transaction(
        server_engine,
        _move_to_server(client_engine, server_engine, 100_000.0),
        _move_to_server(client_engine, server_engine, 2.0),
        unit_price=12_500.0,
        percent_discount=percent,
        fixed_discount=fixed,
    )
    assert _move_to_client(client_engine, server_engine, result.bill) == pytest.approx(
        expected_bill, abs=MONEY_ABSOLUTE_TOLERANCE
    )
    assert _move_to_client(
        client_engine, server_engine, result.updated_balance
    ) == pytest.approx(
        100_000.0 - expected_bill, abs=MONEY_ABSOLUTE_TOLERANCE
    )
    labels = [state["label"] for state in result.trace.states]
    assert "subtotal_after_relinearize_rescale" in labels
    assert "discounted_after_relinearize_rescale" in labels


def test_insufficient_balance_remains_negative_after_server_subtraction(
    client_engine: CkksEngine, server_engine: CkksEngine
) -> None:
    result = evaluate_transaction(
        server_engine,
        _move_to_server(client_engine, server_engine, 1_000.0),
        _move_to_server(client_engine, server_engine, 2.0),
        unit_price=12_500.0,
        percent_discount=0.1,
        fixed_discount=500.0,
    )
    assert _move_to_client(
        client_engine, server_engine, result.updated_balance
    ) == pytest.approx(-21_000.0, abs=MONEY_ABSOLUTE_TOLERANCE)


def test_balanced_profile_exposes_multiplicative_depth_limit(
    client_engine: CkksEngine, server_engine: CkksEngine
) -> None:
    value = _move_to_server(client_engine, server_engine, 1.01)
    multiplications_completed = 0
    observations = [server_engine.ciphertext_state(value)]
    failure = None
    with pytest.raises((RuntimeError, ValueError)):
        while multiplications_completed < 8:
            fresh = _move_to_server(client_engine, server_engine, 1.01)
            try:
                value = server_engine.multiply_relinearize_rescale(value, fresh)
            except (RuntimeError, ValueError) as exc:
                failure = {"type": type(exc).__name__, "message": str(exc)}
                raise
            multiplications_completed += 1
            observations.append(server_engine.ciphertext_state(value))
    assert multiplications_completed >= 2
    assert multiplications_completed < 8
    assert failure is not None
    assert failure["type"] in {"RuntimeError", "ValueError"}
    assert [state["mod_level"] for state in observations] == sorted(
        state["mod_level"] for state in observations
    )
    assert all(state["scale"] > 0 for state in observations)
    assert all(state["size"] == 2 for state in observations)


@pytest.mark.parametrize("item_count", [2, 8])
def test_simd_batch_matches_plaintext_and_separate_evaluations(
    client_engine: CkksEngine,
    server_engine: CkksEngine,
    item_count: int,
) -> None:
    prices = [12_500.0, 7_000.0, 12_500.0, 7_000.0] * 2
    quantities = [1.0, 2.0, 3.0, 1.0, 2.0, 3.0, 1.0, 2.0]
    percents = [0.0, 0.2, 0.1, 0.0, 0.2, 0.1, 0.0, 0.2]
    fixed = [0.0, 0.0, 500.0, 250.0, 0.0, 500.0, 250.0, 0.0]
    prices = prices[:item_count]
    quantities = quantities[:item_count]
    percents = percents[:item_count]
    fixed = fixed[:item_count]

    encrypted_quantities = server_engine.deserialize_ciphertext(
        client_engine.serialize_ciphertext(client_engine.encrypt(quantities))
    )
    batch = evaluate_bill_batch(
        server_engine,
        encrypted_quantities,
        unit_prices=prices,
        percent_discounts=percents,
        fixed_discounts=fixed,
    )
    decrypted_batch = client_engine.decrypt(
        client_engine.deserialize_ciphertext(
            server_engine.serialize_ciphertext(batch.bills)
        )
    )
    expected = [
        price * quantity * (1.0 - percent) - fixed_discount
        for price, quantity, percent, fixed_discount in zip(
            prices, quantities, percents, fixed, strict=True
        )
    ]
    assert list(decrypted_batch[:item_count]) == pytest.approx(
        expected, abs=MONEY_ABSOLUTE_TOLERANCE
    )
    assert list(decrypted_batch[item_count : item_count + 2]) == pytest.approx(
        [0.0, 0.0], abs=MONEY_ABSOLUTE_TOLERANCE
    )

    separate = []
    for price, quantity, percent, fixed_discount in zip(
        prices, quantities, percents, fixed, strict=True
    ):
        result = evaluate_transaction(
            server_engine,
            _move_to_server(client_engine, server_engine, 100_000.0),
            _move_to_server(client_engine, server_engine, quantity),
            unit_price=price,
            percent_discount=percent,
            fixed_discount=fixed_discount,
        )
        separate.append(_move_to_client(client_engine, server_engine, result.bill))
    assert list(decrypted_batch[:item_count]) == pytest.approx(
        separate, abs=MONEY_ABSOLUTE_TOLERANCE
    )
    assert batch.item_count == item_count
    assert batch.trace.states[-1]["label"] == "batch_bills"


@pytest.mark.parametrize("profile_name", ["balanced", "deeper"])
def test_bill_lands_on_the_exact_base_scale(profile_name: str) -> None:
    from shared.profiles import load_profile

    client = CkksEngine.generate_client(load_profile(profile_name))
    server = CkksEngine.from_public_artifacts(client.export_public_artifacts())
    result = evaluate_transaction(
        server,
        _move_to_server(client, server, 2_000_000.0),
        _move_to_server(client, server, 1.0),
        unit_price=1_500_000.0,
        percent_discount=0.2,
        fixed_discount=500.0,
    )
    # a rounded scale would show up as an error proportional to the bill
    assert result.bill.scale == client.profile.scale
    assert _move_to_client(client, server, result.bill) == pytest.approx(1_199_500.0, abs=0.01)
