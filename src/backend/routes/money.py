"""Topup and Transact."""

from __future__ import annotations
from flask import Blueprint, jsonify, request
from backend.evaluator import evaluate_bill_batch, evaluate_topup, evaluate_transaction
from shared.schemas import (
    BatchBillRequest,
    RequestValidationError,
    TopupRequest,
    TransactRequest,
)

from .dependencies import (
    AccountNotFoundError,
    BackendDependencies,
    CatalogNotFoundError,
)


def _error(message: str, status: int):
    return jsonify({"error": {"message": message, "status": status}}), status


def _json_object():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise RequestValidationError("Request body must be a JSON object")
    return payload


def create_money_blueprint(dependencies: BackendDependencies) -> Blueprint:
    blueprint = Blueprint("money", __name__, url_prefix="/api")

    @blueprint.post("/topup")
    def topup():
        try:
            parsed = TopupRequest.parse(_json_object())
            engine = dependencies.keystore.load_engine(parsed.user_id)
            balance = dependencies.storage.load_balance(parsed.user_id)
            amount = engine.deserialize_ciphertext(parsed.amount_ct_b64)
            updated_balance, _trace = evaluate_topup(engine, balance, amount)
            balance_ct_b64 = engine.serialize_ciphertext(updated_balance)
            dependencies.storage.save_balance(parsed.user_id, updated_balance)
            return jsonify(
                {
                    "user_id": parsed.user_id,
                    "balance_ct_b64": balance_ct_b64,
                }
            )
        except RequestValidationError as exc:
            return _error(str(exc), 400)
        except AccountNotFoundError:
            return _error("Account is not activated", 404)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error(f"Invalid ciphertext or cryptographic context: {exc}", 400)

    @blueprint.post("/transact")
    def transact():
        try:
            parsed = TransactRequest.parse(_json_object())
            engine = dependencies.keystore.load_engine(parsed.user_id)
            balance = dependencies.storage.load_balance(parsed.user_id)
            catalog_entry = dependencies.catalog.lookup(
                parsed.product_id, parsed.discount_code
            )
            quantity = engine.deserialize_ciphertext(parsed.quantity_ct_b64)
            metadata = engine.deserialize_ciphertext(parsed.metadata_ct_b64)
            result = evaluate_transaction(
                engine,
                balance,
                quantity,
                unit_price=catalog_entry.unit_price,
                percent_discount=catalog_entry.percent_discount,
                fixed_discount=catalog_entry.fixed_discount,
            )
            bill_ct_b64 = engine.serialize_ciphertext(result.bill)
            balance_ct_b64 = engine.serialize_ciphertext(result.updated_balance)
            transaction_id = dependencies.storage.commit_transaction(
                parsed.user_id,
                result.updated_balance,
                metadata,
                result.bill,
            )
            return jsonify(
                {
                    "transaction_id": transaction_id,
                    "bill_ct_b64": bill_ct_b64,
                    "balance_ct_b64": balance_ct_b64,
                }
            )
        except RequestValidationError as exc:
            return _error(str(exc), 400)
        except AccountNotFoundError:
            return _error("Account is not activated", 404)
        except CatalogNotFoundError:
            return _error("Product or discount code was not found", 400)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error(f"Invalid ciphertext or cryptographic context: {exc}", 400)

    @blueprint.post("/simd/bills")
    def simd_bills():
        try:
            parsed = BatchBillRequest.parse(_json_object())
            engine = dependencies.keystore.load_engine(parsed.user_id)
            if parsed.item_count > engine.slot_count:
                raise RequestValidationError(
                    f"item_count exceeds profile capacity of {engine.slot_count} slots"
                )
            catalog_entries = [
                dependencies.catalog.lookup(item.product_id, item.discount_code)
                for item in parsed.items
            ]
            quantities = engine.deserialize_ciphertext(parsed.quantities_ct_b64)
            result = evaluate_bill_batch(
                engine,
                quantities,
                unit_prices=[entry.unit_price for entry in catalog_entries],
                percent_discounts=[
                    entry.percent_discount for entry in catalog_entries
                ],
                fixed_discounts=[entry.fixed_discount for entry in catalog_entries],
            )
            bills_ct_b64 = engine.serialize_ciphertext(result.bills)
            return jsonify(
                {
                    "item_count": result.item_count,
                    "bills_ct_b64": bills_ct_b64,
                }
            )
        except RequestValidationError as exc:
            return _error(str(exc), 400)
        except AccountNotFoundError:
            return _error("Account is not activated", 404)
        except CatalogNotFoundError:
            return _error("Product or discount code was not found", 400)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error(f"Invalid ciphertext or cryptographic context: {exc}", 400)

    return blueprint
