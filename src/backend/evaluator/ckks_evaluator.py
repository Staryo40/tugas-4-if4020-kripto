from __future__ import annotations
from dataclasses import dataclass, field
from typing import Sequence
from Pyfhel import PyCtxt
from shared.crypto import CkksEngine


@dataclass(slots=True)
class OperationTrace:
    states: list[dict[str, float | int | str]] = field(default_factory=list)

    def record(self, label: str, ciphertext: PyCtxt) -> None:
        self.states.append({"label": label, **CkksEngine.ciphertext_state(ciphertext)})


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    bill: PyCtxt
    updated_balance: PyCtxt
    trace: OperationTrace


@dataclass(frozen=True, slots=True)
class BillEvaluationResult:
    bill: PyCtxt
    trace: OperationTrace


@dataclass(frozen=True, slots=True)
class BatchEvaluationResult:
    bills: PyCtxt
    item_count: int
    trace: OperationTrace


def evaluate_topup(
    engine: CkksEngine, balance: PyCtxt, amount: PyCtxt
) -> tuple[PyCtxt, OperationTrace]:
    trace = OperationTrace()
    trace.record("balance_before_topup", balance)
    trace.record("topup_amount", amount)
    updated = engine.add_aligned(balance, amount)
    trace.record("balance_after_topup", updated)
    return updated, trace


def evaluate_transaction(
    engine: CkksEngine,
    balance: PyCtxt,
    quantity: PyCtxt,
    *,
    unit_price: float,
    percent_discount: float,
    fixed_discount: float,
) -> EvaluationResult:
    trace = OperationTrace()
    trace.record("balance_before_transaction", balance)
    bill_result = evaluate_bill(
        engine,
        quantity,
        unit_price=unit_price,
        percent_discount=percent_discount,
        fixed_discount=fixed_discount,
    )
    trace.states.extend(bill_result.trace.states)
    updated_balance = engine.subtract_aligned(balance, bill_result.bill)
    trace.record("balance_after_transaction", updated_balance)
    return EvaluationResult(
        bill=bill_result.bill,
        updated_balance=updated_balance,
        trace=trace,
    )


def evaluate_bill(
    engine: CkksEngine,
    quantity: PyCtxt,
    *,
    unit_price: float,
    percent_discount: float,
    fixed_discount: float,
) -> BillEvaluationResult:
    if unit_price < 0 or fixed_discount < 0:
        raise ValueError("Catalog prices and fixed discounts must be non-negative")
    if not 0 <= percent_discount <= 1:
        raise ValueError("percent_discount must be between zero and one")

    trace = OperationTrace()
    trace.record("quantity", quantity)

    encrypted_price = engine.encrypt_factor_for(unit_price, quantity)
    trace.record("encrypted_price", encrypted_price)
    subtotal = engine.multiply_relinearize_rescale(encrypted_price, quantity)
    trace.record("subtotal_after_relinearize_rescale", subtotal)

    encrypted_factor = engine.encrypt_factor_for(1.0 - percent_discount, subtotal)
    trace.record("encrypted_discount_factor", encrypted_factor)
    encrypted_fixed = engine.encrypt(fixed_discount)
    trace.record("encrypted_fixed_discount", encrypted_fixed)

    discounted = engine.multiply_relinearize_rescale(subtotal, encrypted_factor)
    trace.record("discounted_after_relinearize_rescale", discounted)

    bill = engine.subtract_aligned(discounted, encrypted_fixed)
    trace.record("bill", bill)
    return BillEvaluationResult(bill=bill, trace=trace)


def evaluate_bill_batch(
    engine: CkksEngine,
    quantities: PyCtxt,
    *,
    unit_prices: Sequence[float],
    percent_discounts: Sequence[float],
    fixed_discounts: Sequence[float],
) -> BatchEvaluationResult:
    """Evaluate independent bills in CKKS slots without updating any balance."""

    item_count = len(unit_prices)
    if item_count == 0:
        raise ValueError("SIMD batch must contain at least one item")
    if item_count > engine.slot_count:
        raise ValueError(
            f"SIMD batch has {item_count} items but capacity is {engine.slot_count}"
        )
    if not (
        len(percent_discounts) == item_count
        and len(fixed_discounts) == item_count
    ):
        raise ValueError("SIMD catalog vectors must have equal lengths")
    if any(price < 0 for price in unit_prices):
        raise ValueError("SIMD unit prices must be non-negative")
    if any(not 0 <= discount <= 1 for discount in percent_discounts):
        raise ValueError("SIMD percentage discounts must be between zero and one")
    if any(discount < 0 for discount in fixed_discounts):
        raise ValueError("SIMD fixed discounts must be non-negative")

    trace = OperationTrace()
    trace.record("batch_quantities", quantities)
    encrypted_prices = engine.encrypt_factor_for(unit_prices, quantities)
    trace.record("batch_encrypted_prices", encrypted_prices)
    subtotals = engine.multiply_relinearize_rescale(
        encrypted_prices, quantities
    )
    trace.record("batch_subtotals_after_relinearize_rescale", subtotals)

    encrypted_factors = engine.encrypt_factor_for(
        [1.0 - discount for discount in percent_discounts], subtotals
    )
    encrypted_fixed = engine.encrypt(fixed_discounts)
    trace.record("batch_encrypted_discount_factors", encrypted_factors)
    trace.record("batch_encrypted_fixed_discounts", encrypted_fixed)
    discounted = engine.multiply_relinearize_rescale(
        subtotals, encrypted_factors
    )
    trace.record("batch_discounted_after_relinearize_rescale", discounted)
    bills = engine.subtract_aligned(discounted, encrypted_fixed)
    trace.record("batch_bills", bills)
    return BatchEvaluationResult(bills=bills, item_count=item_count, trace=trace)
