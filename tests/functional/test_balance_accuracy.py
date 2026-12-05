"""Compare the same purchase sequences on both CKKS profiles with exact decimal arithmetic."""

import csv
import json
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


ROOT = Path(__file__).resolve().parents[2]


class Purchase(NamedTuple):
    product: str
    quantity: str
    discount: str | None = None


# String amounts are top-ups. Each sequence starts with its own zero-balance account.
SEQUENCES = {
    "weekly-shop": ["35000", Purchase("tempe", "1"), Purchase("product-2", "2", "percent-20")],
    "fractional": ["16000.75", Purchase("tomat-merah", "0.5"), Purchase("tempe", "1.25", "fixed-250")],
    "zero-balance": ["7000", Purchase("product-2", "1"), "25000", Purchase("product-1", "1", "both-10-500")],
    "overdraft": ["5000", Purchase("buku-tulis", "1"), Purchase("product-2", "1", "percent-20"), "10000"],
    "repeat-topup": ["8000.25", "10000.50", Purchase("bayam-hijau", "2", "fixed-250"), Purchase("tempe", "1")],
}


def reference_bill(catalog, purchase):
    price = catalog["products"][purchase.product]
    subtotal = price * Decimal(purchase.quantity)
    if purchase.discount is None:
        return subtotal
    rule = catalog["discounts"][purchase.discount]
    return subtotal * (1 - rule["percent_discount"]) - rule["fixed_discount"]


@pytest.mark.parametrize("profile", ["balanced", "deeper"])
def test_balance_accuracy(system, profile):
    catalog = json.loads((ROOT / "data/catalog.json").read_text(), parse_float=Decimal, parse_int=Decimal)
    device = system.device("accuracy")
    rows = []
    for sequence, operations in SEQUENCES.items():
        device.generate_keys(sequence, profile)
        device.activate(sequence)
        balance = Decimal(0)
        for step, operation in enumerate(operations, start=1):
            if isinstance(operation, Purchase):
                response = device.transact(sequence, operation.product, operation.discount, operation.quantity)
                balance -= reference_bill(catalog, operation)
                inputs = {"operation": "purchase", **operation._asdict()}
            else:
                response = device.topup(sequence, operation)
                balance += Decimal(operation)
                inputs = {"operation": "topup", "amount": operation}

            raw = response["balance"]["raw"]
            error = abs(balance - Decimal(str(raw)))
            rows.append({
                "sequence": sequence, "step": step, "operations_in_sequence": len(operations),
                **inputs, "reference_balance": balance, "decrypted_balance": raw,
                "absolute_error": error, "relative_error": error / abs(balance) if balance else "undefined",
            })

    path = ROOT / "results" / "raw" / f"accuracy_{profile}.csv"
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=[
            "sequence", "step", "operations_in_sequence", "operation", "amount", "product", "quantity",
            "discount", "reference_balance", "decrypted_balance", "absolute_error", "relative_error",
        ], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    tolerance = Decimal(str(MONEY_ABSOLUTE_TOLERANCE))
    assert all(row["absolute_error"] <= tolerance for row in rows), f"See {path} for per-step errors"
