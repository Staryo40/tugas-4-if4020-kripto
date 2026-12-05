"""Client-side flows: encrypt inputs, call the server, decrypt results."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from shared.base64_codec import decode_base64
from shared.crypto import CkksEngine

from .api_client import ApiClient
from .keymanager import KeyManager


ID_TOLERANCE = 0.1
PREVIEW_CHARS = 96


class ClientInputError(ValueError):
    pass


def load_id_mapping(path: Path) -> dict:
    mapping = json.loads(Path(path).read_text(encoding="utf-8"))
    for section in ("products", "discount_codes"):
        values = list(mapping[section].values())
        if len(values) != len(set(values)):
            raise ValueError(f"Duplicate numeric IDs in {section}")
    return mapping


def recover_id(value: float) -> tuple[int, bool]:
    nearest = round(value)
    return nearest, abs(value - nearest) <= ID_TOLERANCE


def _ciphertext_info(ciphertext_b64: str) -> dict:
    return {
        # the head is the same SEAL header for every ciphertext, so show the tail
        "preview": ciphertext_b64[-PREVIEW_CHARS:],
        "base64_chars": len(ciphertext_b64),
        "binary_bytes": len(decode_base64(ciphertext_b64)),
    }


def _redact(payload: dict) -> dict:
    shown: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str) and key.endswith("_b64"):
            shown[key] = f"{value[:24]}...{value[-24:]} ({len(value)} chars)"
        else:
            shown[key] = value
    return shown


def _positive_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ClientInputError(f"{field} must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ClientInputError(f"{field} must be a number") from exc
    if not math.isfinite(number) or number <= 0:
        raise ClientInputError(f"{field} must be a positive number")
    return number


class ClientService:
    def __init__(self, keys: KeyManager, api: ApiClient, id_mapping: dict) -> None:
        self.keys = keys
        self.api = api
        self.mapping = id_mapping
        self._product_names = {v: k for k, v in id_mapping["products"].items()}
        self._discount_names = {v: k for k, v in id_mapping["discount_codes"].items()}

    def _decrypt(self, engine: CkksEngine, ciphertext_b64: str, slots: int = 1) -> list[float]:
        values = engine.decrypt(engine.deserialize_ciphertext(ciphertext_b64))
        return [float(value) for value in values[:slots]]

    def _money(self, engine: CkksEngine, ciphertext_b64: str) -> dict:
        raw = self._decrypt(engine, ciphertext_b64)[0]
        return {
            "raw": raw,
            "display": round(raw, 2) or 0.0,
            "negative": raw < -0.005,
            "ciphertext": _ciphertext_info(ciphertext_b64),
        }

    def generate_keys(self, user_id: str, profile_name: str) -> dict:
        engine = self.keys.generate(user_id, profile_name)
        return {"user_id": user_id, "profile_name": engine.profile.name, "slots": engine.slot_count}

    def activate(self, user_id: str) -> dict:
        engine = self.keys.load(user_id)
        public = engine.export_public_artifacts()
        payload = {
            "user_id": user_id,
            "profile_name": public.profile_name,
            "format_version": public.format_version,
            "context_b64": public.context_b64,
            "public_key_b64": public.public_key_b64,
            "relin_key_b64": public.relin_key_b64,
            "initial_balance_ct_b64": engine.serialize_ciphertext(engine.encrypt(0.0)),
        }
        response = self.api.activate(payload)
        return {
            "user_id": user_id,
            "status": response["status"],
            "balance": self._money(engine, response["balance_ct_b64"]),
            "request": _redact(payload),
        }

    def check_balance(self, user_id: str) -> dict:
        engine = self.keys.load(user_id)
        response = self.api.check_balance(user_id)
        return {"user_id": user_id, "balance": self._money(engine, response["balance_ct_b64"])}

    def topup(self, user_id: str, amount: Any) -> dict:
        value = _positive_number(amount, "amount")
        engine = self.keys.load(user_id)
        payload = {
            "user_id": user_id,
            "amount_ct_b64": engine.serialize_ciphertext(engine.encrypt(value)),
        }
        response = self.api.topup(payload)
        return {
            "user_id": user_id,
            "amount": value,
            "amount_ciphertext": _ciphertext_info(payload["amount_ct_b64"]),
            "balance": self._money(engine, response["balance_ct_b64"]),
            "request": _redact(payload),
        }

    def transact(
        self, user_id: str, product_id: str, discount_code: str | None, quantity: Any
    ) -> dict:
        value = _positive_number(quantity, "quantity")
        discount_key = discount_code or "none"
        if product_id not in self.mapping["products"]:
            raise ClientInputError(f"Unknown product '{product_id}'")
        if discount_key not in self.mapping["discount_codes"]:
            raise ClientInputError(f"Unknown discount code '{discount_code}'")
        engine = self.keys.load(user_id)
        metadata = [
            float(self.mapping["products"][product_id]),
            value,
            float(self.mapping["discount_codes"][discount_key]),
        ]
        payload = {
            "user_id": user_id,
            "product_id": product_id,
            "discount_code": None if discount_key == "none" else discount_key,
            "quantity_ct_b64": engine.serialize_ciphertext(engine.encrypt(value)),
            "metadata_ct_b64": engine.serialize_ciphertext(engine.encrypt(metadata)),
        }
        response = self.api.transact(payload)
        return {
            "user_id": user_id,
            "transaction_id": response["transaction_id"],
            "bill": self._money(engine, response["bill_ct_b64"]),
            "balance": self._money(engine, response["balance_ct_b64"]),
            "request": _redact(payload),
        }

    def simd_bills(self, user_id: str, items: list[dict]) -> dict:
        """Quote several bills at once, one slot per item, without touching the balance."""
        if not items:
            raise ClientInputError("At least one item is required")
        quantities = []
        open_items = []
        for item in items:
            product_id = item.get("product_id")
            discount_key = item.get("discount_code") or "none"
            if product_id not in self.mapping["products"]:
                raise ClientInputError(f"Unknown product '{product_id}'")
            if discount_key not in self.mapping["discount_codes"]:
                raise ClientInputError(f"Unknown discount code '{item.get('discount_code')}'")
            quantities.append(_positive_number(item.get("quantity"), "quantity"))
            open_items.append({
                "product_id": product_id,
                "discount_code": None if discount_key == "none" else discount_key,
            })
        engine = self.keys.load(user_id)
        payload = {
            "user_id": user_id,
            "item_count": len(items),
            "items": open_items,
            "quantities_ct_b64": engine.serialize_ciphertext(engine.encrypt(quantities)),
        }
        response = self.api.simd_bills(payload)
        bills = self._decrypt(engine, response["bills_ct_b64"], slots=response["item_count"])
        return {
            "user_id": user_id,
            "item_count": response["item_count"],
            "bills": bills,
            "quantities_ciphertext": _ciphertext_info(payload["quantities_ct_b64"]),
            "bills_ciphertext": _ciphertext_info(response["bills_ct_b64"]),
            "request": _redact(payload),
        }

    def history(self, user_id: str) -> dict:
        engine = self.keys.load(user_id)
        response = self.api.get_transactions(user_id)
        items = []
        for record in response["transactions"]:
            product_raw, quantity_raw, discount_raw = self._decrypt(
                engine, record["metadata_ct_b64"], slots=3
            )
            product_number, product_ok = recover_id(product_raw)
            discount_number, discount_ok = recover_id(discount_raw)
            items.append(
                {
                    "transaction_id": record["transaction_id"],
                    "product_id": self._product_names.get(product_number, f"#{product_number}"),
                    "discount_code": self._discount_names.get(discount_number, f"#{discount_number}"),
                    "ids_reliable": product_ok and discount_ok,
                    "metadata_raw": [product_raw, quantity_raw, discount_raw],
                    "quantity": round(quantity_raw, 4),
                    "metadata_ciphertext": _ciphertext_info(record["metadata_ct_b64"]),
                    "bill": self._money(engine, record["bill_ct_b64"]),
                }
            )
        return {"user_id": user_id, "transactions": items}
