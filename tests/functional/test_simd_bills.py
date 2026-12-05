"""SIMD bonus: several bills in the slots of one ciphertext, checked against references and single bills."""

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
ITEMS = [
    {"product_id": "beras-pandan-wangi", "discount_code": "percent-20", "quantity": "1"},
    {"product_id": "tempe", "discount_code": "fixed-250", "quantity": "3"},
    {"product_id": "kopi-gayo", "discount_code": "both-10-500", "quantity": "2"},
    {"product_id": "product-2", "discount_code": None, "quantity": "1.5"},
    {"product_id": "telur-ayam", "discount_code": "percent-20", "quantity": "2"},
    {"product_id": "bayam-hijau", "discount_code": None, "quantity": "4"},
    {"product_id": "botol-minum", "discount_code": "both-10-500", "quantity": "1"},
    {"product_id": "kertas-a4", "discount_code": "fixed-250", "quantity": "0.5"},
]


def reference_bill(item: dict) -> Decimal:
    subtotal = CATALOG["products"][item["product_id"]] * Decimal(item["quantity"])
    if item["discount_code"] is None:
        return subtotal
    rule = CATALOG["discounts"][item["discount_code"]]
    return subtotal * (1 - rule["percent_discount"]) - rule["fixed_discount"]


@pytest.mark.parametrize("profile", ["balanced", "deeper"])
@pytest.mark.parametrize("item_count", [2, 8])
def test_simd_bills(system, record, profile, item_count) -> None:
    device = system.device("first")
    device.generate_keys("alice", profile)
    device.activate("alice")
    device.topup("alice", 10_000)
    items = ITEMS[:item_count]

    balance_before = device.api.check_balance("alice")
    batch = device.simd_bills("alice", items)
    singles = [device.simd_bills("alice", [item])["bills"][0] for item in items]
    references = [reference_bill(item) for item in items]

    slots = [
        {**item, "reference": str(reference), "batch_slot": batch_value, "single_request": single,
         "batch_error": abs(batch_value - float(reference)), "batch_vs_single": abs(batch_value - single)}
        for item, reference, batch_value, single in zip(items, references, batch["bills"], singles)
    ]
    record(
        f"SIMD-{profile}-{item_count}",
        input={"profile": profile, "items": items},
        steps=["Encrypt every quantity into one ciphertext, one slot per item",
               "POST /api/simd/bills once and decrypt the first item_count slots",
               "Send each item alone with item_count 1 for comparison",
               "Check the balance and history did not change"],
        expected={"references": [str(r) for r in references], "tolerance": MONEY_ABSOLUTE_TOLERANCE,
                  "ciphertexts_per_direction": 1},
        actual={"slots": slots, "item_count": batch["item_count"],
                "quantities_ciphertext": batch["quantities_ciphertext"],
                "bills_ciphertext": batch["bills_ciphertext"]},
    )

    assert batch["item_count"] == item_count
    assert isinstance(batch["request"]["quantities_ct_b64"], str)
    for slot in slots:
        assert slot["batch_error"] <= MONEY_ABSOLUTE_TOLERANCE
        assert slot["batch_vs_single"] <= MONEY_ABSOLUTE_TOLERANCE
    assert device.api.check_balance("alice") == balance_before
    assert device.api.get_transactions("alice")["transactions"] == []
