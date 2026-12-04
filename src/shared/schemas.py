"""Framework-neutral validation for Person B's Flask endpoints."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

from .base64_codec import decode_base64


IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


class RequestValidationError(ValueError):
    pass


def _require_exact_fields(payload: Mapping[str, Any], expected: set[str]) -> None:
    if set(payload) != expected:
        missing = sorted(expected - set(payload))
        unexpected = sorted(set(payload) - expected)
        raise RequestValidationError(
            f"Invalid fields; missing={missing}, unexpected={unexpected}"
        )


def _identifier(payload: Mapping[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not IDENTIFIER_PATTERN.fullmatch(value):
        raise RequestValidationError(f"{field} is not a valid identifier")
    return value


def _optional_identifier(payload: Mapping[str, Any], field: str) -> str | None:
    value = payload.get(field)
    if value is not None and (
        not isinstance(value, str) or not IDENTIFIER_PATTERN.fullmatch(value)
    ):
        raise RequestValidationError(f"{field} must be null or a valid identifier")
    return value


def _ciphertext(payload: Mapping[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str):
        raise RequestValidationError(f"{field} must be a Base64 string")
    try:
        decode_base64(value)
    except ValueError as exc:
        raise RequestValidationError(f"{field} is not valid Base64") from exc
    return value


@dataclass(frozen=True, slots=True)
class ActivateRequest:
    user_id: str
    profile_name: str
    format_version: int
    context_b64: str
    public_key_b64: str
    relin_key_b64: str
    initial_balance_ct_b64: str

    @classmethod
    def parse(cls, payload: Mapping[str, Any]) -> "ActivateRequest":
        fields = {
            "user_id",
            "profile_name",
            "format_version",
            "context_b64",
            "public_key_b64",
            "relin_key_b64",
            "initial_balance_ct_b64",
        }
        _require_exact_fields(payload, fields)
        version = payload.get("format_version")
        if type(version) is not int or version != 1:
            raise RequestValidationError("format_version must be integer 1")
        return cls(
            user_id=_identifier(payload, "user_id"),
            profile_name=_identifier(payload, "profile_name"),
            format_version=version,
            context_b64=_ciphertext(payload, "context_b64"),
            public_key_b64=_ciphertext(payload, "public_key_b64"),
            relin_key_b64=_ciphertext(payload, "relin_key_b64"),
            initial_balance_ct_b64=_ciphertext(payload, "initial_balance_ct_b64"),
        )


@dataclass(frozen=True, slots=True)
class ActivateResponse:
    user_id: str
    status: str
    balance_ct_b64: str


@dataclass(frozen=True, slots=True)
class BalanceResponse:
    user_id: str
    balance_ct_b64: str


@dataclass(frozen=True, slots=True)
class TopupRequest:
    user_id: str
    amount_ct_b64: str

    @classmethod
    def parse(cls, payload: Mapping[str, Any]) -> "TopupRequest":
        _require_exact_fields(payload, {"user_id", "amount_ct_b64"})
        return cls(
            user_id=_identifier(payload, "user_id"),
            amount_ct_b64=_ciphertext(payload, "amount_ct_b64"),
        )


@dataclass(frozen=True, slots=True)
class TopupResponse(BalanceResponse):
    pass


@dataclass(frozen=True, slots=True)
class TransactRequest:
    user_id: str
    product_id: str
    discount_code: str | None
    quantity_ct_b64: str
    metadata_ct_b64: str

    @classmethod
    def parse(cls, payload: Mapping[str, Any]) -> "TransactRequest":
        _require_exact_fields(
            payload,
            {
                "user_id",
                "product_id",
                "discount_code",
                "quantity_ct_b64",
                "metadata_ct_b64",
            },
        )
        discount_code = _optional_identifier(payload, "discount_code")
        return cls(
            user_id=_identifier(payload, "user_id"),
            product_id=_identifier(payload, "product_id"),
            discount_code=discount_code,
            quantity_ct_b64=_ciphertext(payload, "quantity_ct_b64"),
            metadata_ct_b64=_ciphertext(payload, "metadata_ct_b64"),
        )


@dataclass(frozen=True, slots=True)
class TransactResponse:
    transaction_id: str
    bill_ct_b64: str
    balance_ct_b64: str


@dataclass(frozen=True, slots=True)
class TransactionHistoryItem:
    transaction_id: str
    metadata_ct_b64: str
    bill_ct_b64: str


@dataclass(frozen=True, slots=True)
class TransactionHistoryResponse:
    user_id: str
    transactions: tuple[TransactionHistoryItem, ...]


@dataclass(frozen=True, slots=True)
class BatchBillItem:
    product_id: str
    discount_code: str | None

    @classmethod
    def parse(cls, payload: Mapping[str, Any]) -> "BatchBillItem":
        _require_exact_fields(payload, {"product_id", "discount_code"})
        return cls(
            product_id=_identifier(payload, "product_id"),
            discount_code=_optional_identifier(payload, "discount_code"),
        )


@dataclass(frozen=True, slots=True)
class BatchBillRequest:
    user_id: str
    item_count: int
    items: tuple[BatchBillItem, ...]
    quantities_ct_b64: str

    @classmethod
    def parse(cls, payload: Mapping[str, Any]) -> "BatchBillRequest":
        _require_exact_fields(
            payload, {"user_id", "item_count", "items", "quantities_ct_b64"}
        )
        item_count = payload.get("item_count")
        if type(item_count) is not int or item_count <= 0:
            raise RequestValidationError("item_count must be a positive integer")
        raw_items = payload.get("items")
        if not isinstance(raw_items, list) or not all(
            isinstance(item, Mapping) for item in raw_items
        ):
            raise RequestValidationError("items must be an array of JSON objects")
        if len(raw_items) != item_count:
            raise RequestValidationError("item_count must equal the number of items")
        return cls(
            user_id=_identifier(payload, "user_id"),
            item_count=item_count,
            items=tuple(BatchBillItem.parse(item) for item in raw_items),
            quantities_ct_b64=_ciphertext(payload, "quantities_ct_b64"),
        )


@dataclass(frozen=True, slots=True)
class BatchBillResponse:
    item_count: int
    bills_ct_b64: str
