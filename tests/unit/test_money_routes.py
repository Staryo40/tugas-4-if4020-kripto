from __future__ import annotations

import pytest

from backend.routes.mocks import MockStorage
from shared.crypto import CkksEngine, MONEY_ABSOLUTE_TOLERANCE


def _decrypt_response_value(
    client_engine: CkksEngine, payload: dict, field: str
) -> float:
    return float(client_engine.decrypt(client_engine.deserialize_ciphertext(payload[field]))[0])


def test_topup_route_returns_only_encrypted_balance(
    flask_client, client_engine: CkksEngine
) -> None:
    amount_b64 = client_engine.serialize_ciphertext(client_engine.encrypt(250.75))
    response = flask_client.post(
        "/api/topup", json={"user_id": "user-1", "amount_ct_b64": amount_b64}
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert set(payload) == {"user_id", "balance_ct_b64"}
    assert _decrypt_response_value(
        client_engine, payload, "balance_ct_b64"
    ) == pytest.approx(100_250.75, abs=0.01)
    assert "250.75" not in response.get_data(as_text=True)


def test_transact_route_uses_mock_catalog_and_commits_history_atomically(
    flask_client, client_engine: CkksEngine, mock_dependencies
) -> None:
    response = flask_client.post(
        "/api/transact",
        json={
            "user_id": "user-1",
            "product_id": "product-1",
            "discount_code": "both-10-500",
            "quantity_ct_b64": client_engine.serialize_ciphertext(
                client_engine.encrypt(2.0)
            ),
            "metadata_ct_b64": client_engine.serialize_ciphertext(
                client_engine.encrypt([1.0, 2.0, 1.0])
            ),
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert set(payload) == {"transaction_id", "bill_ct_b64", "balance_ct_b64"}
    assert _decrypt_response_value(client_engine, payload, "bill_ct_b64") == pytest.approx(
        22_000.0, abs=MONEY_ABSOLUTE_TOLERANCE
    )
    assert _decrypt_response_value(
        client_engine, payload, "balance_ct_b64"
    ) == pytest.approx(78_000.0, abs=MONEY_ABSOLUTE_TOLERANCE)
    storage = mock_dependencies.storage
    assert isinstance(storage, MockStorage)
    assert len(storage.history) == 1


def test_invalid_base64_returns_400_without_changing_balance_or_history(
    flask_client, mock_dependencies
) -> None:
    storage = mock_dependencies.storage
    assert isinstance(storage, MockStorage)
    original_balance = storage.balances["user-1"].to_bytes()

    response = flask_client.post(
        "/api/topup",
        json={"user_id": "user-1", "amount_ct_b64": "not base64!"},
    )
    assert response.status_code == 400
    assert storage.balances["user-1"].to_bytes() == original_balance
    assert storage.history == []


def test_valid_base64_with_invalid_ciphertext_returns_400_without_mutation(
    flask_client, mock_dependencies
) -> None:
    storage = mock_dependencies.storage
    assert isinstance(storage, MockStorage)
    original_balance = storage.balances["user-1"].to_bytes()

    response = flask_client.post(
        "/api/topup",
        json={"user_id": "user-1", "amount_ct_b64": "bm90LWEta2tzLWNpcGhlcnRleHQ="},
    )
    assert response.status_code == 400
    assert storage.balances["user-1"].to_bytes() == original_balance
    assert storage.history == []


def test_unknown_catalog_entry_does_not_change_balance_or_history(
    flask_client, client_engine: CkksEngine, mock_dependencies
) -> None:
    storage = mock_dependencies.storage
    assert isinstance(storage, MockStorage)
    original_balance = storage.balances["user-1"].to_bytes()
    response = flask_client.post(
        "/api/transact",
        json={
            "user_id": "user-1",
            "product_id": "unknown-product",
            "discount_code": None,
            "quantity_ct_b64": client_engine.serialize_ciphertext(
                client_engine.encrypt(2.0)
            ),
            "metadata_ct_b64": client_engine.serialize_ciphertext(
                client_engine.encrypt([99.0, 2.0, 0.0])
            ),
        },
    )
    assert response.status_code == 400
    assert storage.balances["user-1"].to_bytes() == original_balance
    assert storage.history == []


def test_unactivated_account_returns_documented_404(
    flask_client, client_engine: CkksEngine
) -> None:
    response = flask_client.post(
        "/api/topup",
        json={
            "user_id": "unknown-user",
            "amount_ct_b64": client_engine.serialize_ciphertext(
                client_engine.encrypt(10.0)
            ),
        },
    )
    assert response.status_code == 404


def test_wrong_json_shape_returns_400(flask_client) -> None:
    response = flask_client.post("/api/topup", json=["not", "an", "object"])
    assert response.status_code == 400


def test_topup_serialization_failure_does_not_mutate_storage(
    flask_client, client_engine: CkksEngine, mock_dependencies, monkeypatch
) -> None:
    storage = mock_dependencies.storage
    assert isinstance(storage, MockStorage)
    original_balance = storage.balances["user-1"].to_bytes()
    amount_ct_b64 = client_engine.serialize_ciphertext(client_engine.encrypt(10.0))
    engine = mock_dependencies.keystore.engines["user-1"]

    def fail_serialization(_ciphertext):
        raise RuntimeError("forced serialization failure")

    monkeypatch.setattr(engine, "serialize_ciphertext", fail_serialization)
    response = flask_client.post(
        "/api/topup",
        json={"user_id": "user-1", "amount_ct_b64": amount_ct_b64},
    )
    assert response.status_code == 400
    assert storage.balances["user-1"].to_bytes() == original_balance
    assert storage.history == []


def test_transaction_serialization_failure_does_not_commit(
    flask_client, client_engine: CkksEngine, mock_dependencies, monkeypatch
) -> None:
    storage = mock_dependencies.storage
    assert isinstance(storage, MockStorage)
    original_balance = storage.balances["user-1"].to_bytes()
    quantity_ct_b64 = client_engine.serialize_ciphertext(client_engine.encrypt(2.0))
    metadata_ct_b64 = client_engine.serialize_ciphertext(
        client_engine.encrypt([1.0, 2.0, 1.0])
    )
    engine = mock_dependencies.keystore.engines["user-1"]

    def fail_serialization(_ciphertext):
        raise RuntimeError("forced serialization failure")

    monkeypatch.setattr(engine, "serialize_ciphertext", fail_serialization)
    response = flask_client.post(
        "/api/transact",
        json={
            "user_id": "user-1",
            "product_id": "product-1",
            "discount_code": "both-10-500",
            "quantity_ct_b64": quantity_ct_b64,
            "metadata_ct_b64": metadata_ct_b64,
        },
    )
    assert response.status_code == 400
    assert storage.balances["user-1"].to_bytes() == original_balance
    assert storage.history == []


@pytest.mark.parametrize("item_count", [2, 8])
def test_simd_route_returns_one_bill_ciphertext_without_mutating_storage(
    flask_client,
    client_engine: CkksEngine,
    mock_dependencies,
    item_count: int,
) -> None:
    storage = mock_dependencies.storage
    assert isinstance(storage, MockStorage)
    original_balance = storage.balances["user-1"].to_bytes()
    item_patterns = [
        ("product-1", None, 1.0, 12_500.0),
        ("product-2", "percent-20", 2.0, 11_200.0),
        ("product-1", "both-10-500", 3.0, 33_250.0),
        ("product-2", "fixed-250", 1.0, 6_750.0),
        ("product-1", "percent-20", 2.0, 20_000.0),
        ("product-2", "both-10-500", 3.0, 18_400.0),
        ("product-1", "fixed-250", 1.0, 12_250.0),
        ("product-2", None, 2.0, 14_000.0),
    ][:item_count]
    response = flask_client.post(
        "/api/simd/bills",
        json={
            "user_id": "user-1",
            "item_count": item_count,
            "items": [
                {"product_id": product_id, "discount_code": discount_code}
                for product_id, discount_code, _quantity, _expected in item_patterns
            ],
            "quantities_ct_b64": client_engine.serialize_ciphertext(
                client_engine.encrypt(
                    [quantity for _p, _d, quantity, _e in item_patterns]
                )
            ),
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert set(payload) == {"item_count", "bills_ct_b64"}
    assert payload["item_count"] == item_count
    bills = client_engine.decrypt(
        client_engine.deserialize_ciphertext(payload["bills_ct_b64"])
    )
    assert list(bills[:item_count]) == pytest.approx(
        [expected for _p, _d, _q, expected in item_patterns],
        abs=MONEY_ABSOLUTE_TOLERANCE,
    )
    assert storage.balances["user-1"].to_bytes() == original_balance
    assert storage.history == []


def test_simd_route_rejects_batch_above_profile_capacity(
    flask_client, client_engine: CkksEngine
) -> None:
    item_count = 4097
    response = flask_client.post(
        "/api/simd/bills",
        json={
            "user_id": "user-1",
            "item_count": item_count,
            "items": [
                {"product_id": "product-1", "discount_code": None}
                for _ in range(item_count)
            ],
            "quantities_ct_b64": client_engine.serialize_ciphertext(
                client_engine.encrypt(1.0)
            ),
        },
    )
    assert response.status_code == 400
    assert "capacity" in response.get_json()["error"]["message"]
