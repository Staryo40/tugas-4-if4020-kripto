from __future__ import annotations

from dataclasses import asdict

import pytest

from shared.base64_codec import encode_base64
from shared.crypto import CkksEngine
from shared.schemas import (
    ActivateRequest,
    BatchBillRequest,
    BalanceResponse,
    RequestValidationError,
    TransactionHistoryItem,
    TransactionHistoryResponse,
)


def test_activate_schema_accepts_only_public_artifacts_and_encrypted_zero(
    client_engine: CkksEngine,
) -> None:
    public = client_engine.export_public_artifacts()
    encrypted_zero = client_engine.serialize_ciphertext(client_engine.encrypt(0.0))
    parsed = ActivateRequest.parse(
        {
            "user_id": "user-1",
            "profile_name": public.profile_name,
            "format_version": public.format_version,
            "context_b64": public.context_b64,
            "public_key_b64": public.public_key_b64,
            "relin_key_b64": public.relin_key_b64,
            "initial_balance_ct_b64": encrypted_zero,
        }
    )
    assert parsed.user_id == "user-1"
    assert "secret" not in " ".join(asdict(parsed)).lower()


def test_activate_schema_rejects_a_network_secret_key(
    client_engine: CkksEngine,
) -> None:
    public = client_engine.export_public_artifacts()
    with pytest.raises(RequestValidationError, match="unexpected"):
        ActivateRequest.parse(
            {
                "user_id": "user-1",
                "profile_name": public.profile_name,
                "format_version": public.format_version,
                "context_b64": public.context_b64,
                "public_key_b64": public.public_key_b64,
                "relin_key_b64": public.relin_key_b64,
                "initial_balance_ct_b64": encode_base64(b"encrypted-zero"),
                "secret_key_b64": client_engine.export_secret_artifacts().secret_key_b64,
            }
        )


def test_account_response_contracts_contain_only_ciphertexts_for_sensitive_values() -> None:
    balance = BalanceResponse(user_id="user-1", balance_ct_b64="Y2lwaGVydGV4dA==")
    history = TransactionHistoryResponse(
        user_id="user-1",
        transactions=(
            TransactionHistoryItem(
                transaction_id="tx-1",
                metadata_ct_b64="bWV0YWRhdGE=",
                bill_ct_b64="YmlsbA==",
            ),
        ),
    )
    assert set(asdict(balance)) == {"user_id", "balance_ct_b64"}
    assert set(asdict(history)["transactions"][0]) == {
        "transaction_id",
        "metadata_ct_b64",
        "bill_ct_b64",
    }


def test_simd_schema_requires_item_count_to_match_items(
    client_engine: CkksEngine,
) -> None:
    with pytest.raises(RequestValidationError, match="item_count"):
        BatchBillRequest.parse(
            {
                "user_id": "user-1",
                "item_count": 2,
                "items": [{"product_id": "product-1", "discount_code": None}],
                "quantities_ct_b64": client_engine.serialize_ciphertext(
                    client_engine.encrypt([1.0, 2.0])
                ),
            }
        )
