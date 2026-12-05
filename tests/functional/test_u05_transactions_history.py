"""U05: percent, fixed and combined discounts, then the full history through GetTransact."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


CATALOG = json.loads(
    (Path(__file__).resolve().parents[2] / "data" / "catalog.json").read_text(encoding="utf-8"),
    parse_float=Decimal, parse_int=Decimal,
)
TOPUP = Decimal(200_000)
PURCHASES = [
    ("beras-pandan-wangi", "percent-20", "1"),
    ("tempe", "fixed-250", "3"),
    ("kopi-gayo", "both-10-500", "2"),
    ("product-2", None, "1.5"),
]


def reference_bill(product: str, discount: str | None, quantity: str) -> Decimal:
    subtotal = CATALOG["products"][product] * Decimal(quantity)
    if discount is None:
        return subtotal
    rule = CATALOG["discounts"][discount]
    return subtotal * (1 - rule["percent_discount"]) - rule["fixed_discount"]


@pytest.mark.parametrize("profile", ["balanced", "deeper"])
def test_u05_transactions_and_history(system, record, profile) -> None:
    device = system.device("first")
    device.generate_keys("alice", profile)
    device.activate("alice")
    device.topup("alice", str(TOPUP))

    balance = TOPUP
    purchases = []
    for product, discount, quantity in PURCHASES:
        expected = reference_bill(product, discount, quantity)
        balance -= expected
        response = device.transact("alice", product, discount, quantity)
        purchases.append({
            "product": product, "discount": discount, "quantity": quantity,
            "transaction_id": response["transaction_id"],
            "expected_bill": str(expected), "bill_raw": response["bill"]["raw"],
            "expected_balance": str(balance), "balance_raw": response["balance"]["raw"],
        })
    final_raw = device.check_balance("alice")["balance"]["raw"]
    history = device.history("alice")["transactions"]

    record(
        f"U05-{profile}",
        input={"user_id": "alice", "profile": profile, "topup": str(TOPUP),
               "purchases": [dict(zip(("product", "discount", "quantity"), p)) for p in PURCHASES]},
        steps=["Activate and top up", "Buy once per discount mode and decrypt each bill and balance",
               "CheckBalance", "GetTransact and decrypt every entry"],
        expected={"final_balance": str(balance), "history_length": len(PURCHASES)},
        actual={
            "purchases": purchases,
            "final_balance_raw": final_raw,
            "history": [
                {k: item[k] for k in ("transaction_id", "product_id", "discount_code", "quantity",
                                      "ids_reliable", "metadata_raw")}
                | {"bill_raw": item["bill"]["raw"]}
                for item in history
            ],
        },
    )

    for row in purchases:
        assert row["bill_raw"] == pytest.approx(float(row["expected_bill"]), abs=MONEY_ABSOLUTE_TOLERANCE)
        assert row["balance_raw"] == pytest.approx(float(row["expected_balance"]), abs=MONEY_ABSOLUTE_TOLERANCE)
    assert final_raw == pytest.approx(float(balance), abs=MONEY_ABSOLUTE_TOLERANCE)

    assert len(history) == len(PURCHASES)
    for item, row, (product, discount, quantity) in zip(history, purchases, PURCHASES):
        assert item["transaction_id"] == row["transaction_id"]
        assert item["ids_reliable"]
        assert item["product_id"] == product
        assert item["discount_code"] == (discount or "none")
        assert item["quantity"] == pytest.approx(float(quantity), abs=1e-3)
        assert item["bill"]["raw"] == pytest.approx(float(row["expected_bill"]), abs=MONEY_ABSOLUTE_TOLERANCE)
