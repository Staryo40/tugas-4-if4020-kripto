from __future__ import annotations

import pytest

from backend.app import create_app
from backend.routes.dependencies import BackendDependencies
from backend.routes.mocks import MockCatalog, MockKeyStore, MockStorage
from shared.crypto import MONEY_ABSOLUTE_TOLERANCE, CkksEngine


@pytest.fixture()
def empty_client():
    dependencies = BackendDependencies(
        keystore=MockKeyStore({}), catalog=MockCatalog(), storage=MockStorage({})
    )
    return create_app(dependencies, testing=True).test_client(), dependencies


def _activation_payload(engine: CkksEngine, user_id: str = "alice") -> dict:
    public = engine.export_public_artifacts()
    return {
        "user_id": user_id,
        "profile_name": public.profile_name,
        "format_version": public.format_version,
        "context_b64": public.context_b64,
        "public_key_b64": public.public_key_b64,
        "relin_key_b64": public.relin_key_b64,
        "initial_balance_ct_b64": engine.serialize_ciphertext(engine.encrypt(0.0)),
    }


def _decrypt(engine: CkksEngine, ciphertext_b64: str) -> float:
    return float(engine.decrypt(engine.deserialize_ciphertext(ciphertext_b64))[0])


def test_activate_then_check_balance(empty_client, client_engine: CkksEngine) -> None:
    client, _ = empty_client
    response = client.post("/api/activate", json=_activation_payload(client_engine))
    assert response.status_code == 201
    body = response.get_json()
    assert set(body) == {"user_id", "status", "balance_ct_b64"}
    assert _decrypt(client_engine, body["balance_ct_b64"]) == pytest.approx(
        0.0, abs=MONEY_ABSOLUTE_TOLERANCE
    )

    balance = client.get("/api/balance/alice")
    assert balance.status_code == 200
    assert _decrypt(client_engine, balance.get_json()["balance_ct_b64"]) == pytest.approx(
        0.0, abs=MONEY_ABSOLUTE_TOLERANCE
    )


def test_activate_twice_is_conflict(empty_client, client_engine: CkksEngine) -> None:
    client, _ = empty_client
    assert client.post("/api/activate", json=_activation_payload(client_engine)).status_code == 201
    assert client.post("/api/activate", json=_activation_payload(client_engine)).status_code == 409


def test_activate_rejects_bad_payloads_without_saving(
    empty_client, client_engine: CkksEngine
) -> None:
    client, dependencies = empty_client
    assert client.post("/api/activate", data="not json").status_code == 400

    payload = _activation_payload(client_engine)
    payload["public_key_b64"] = "!!!"
    assert client.post("/api/activate", json=payload).status_code == 400

    payload = _activation_payload(client_engine)
    payload["profile_name"] = "missing-profile"
    assert client.post("/api/activate", json=payload).status_code == 400

    assert dependencies.keystore.engines == {}
    assert dependencies.storage.balances == {}


def test_activate_rolls_back_keys_when_storage_fails(client_engine: CkksEngine) -> None:
    class FailingStorage(MockStorage):
        def create_account(self, user_id, balance):
            raise RuntimeError("disk full")

    keystore = MockKeyStore({})
    app = create_app(
        BackendDependencies(keystore=keystore, catalog=MockCatalog(), storage=FailingStorage({})),
        testing=True,
    )
    response = app.test_client().post("/api/activate", json=_activation_payload(client_engine))
    assert response.status_code == 400
    assert keystore.engines == {}


def test_inactive_account_returns_404(empty_client) -> None:
    client, _ = empty_client
    assert client.get("/api/balance/ghost").status_code == 404
    assert client.get("/api/transactions/ghost").status_code == 404


def test_invalid_user_id_returns_400(empty_client) -> None:
    client, _ = empty_client
    assert client.get("/api/balance/bad%20id").status_code == 400


def test_history_lists_encrypted_transactions(empty_client, client_engine: CkksEngine) -> None:
    client, _ = empty_client
    client.post("/api/activate", json=_activation_payload(client_engine))
    client.post(
        "/api/topup",
        json={
            "user_id": "alice",
            "amount_ct_b64": client_engine.serialize_ciphertext(client_engine.encrypt(100_000.0)),
        },
    )
    for _ in range(2):
        response = client.post(
            "/api/transact",
            json={
                "user_id": "alice",
                "product_id": "product-1",
                "discount_code": "both-10-500",
                "quantity_ct_b64": client_engine.serialize_ciphertext(client_engine.encrypt(2.0)),
                "metadata_ct_b64": client_engine.serialize_ciphertext(
                    client_engine.encrypt([1.0, 2.0, 3.0])
                ),
            },
        )
        assert response.status_code == 200

    history = client.get("/api/transactions/alice")
    assert history.status_code == 200
    transactions = history.get_json()["transactions"]
    assert len(transactions) == 2
    assert len({item["transaction_id"] for item in transactions}) == 2
    for item in transactions:
        assert set(item) == {"transaction_id", "metadata_ct_b64", "bill_ct_b64"}
        assert _decrypt(client_engine, item["bill_ct_b64"]) == pytest.approx(
            22_000.0, abs=MONEY_ABSOLUTE_TOLERANCE
        )
        metadata = client_engine.decrypt(
            client_engine.deserialize_ciphertext(item["metadata_ct_b64"])
        )[:3]
        assert [round(value) for value in metadata] == [1, 2, 3]
    assert "22000" not in history.get_data(as_text=True)


def test_catalog_lists_public_prices(empty_client) -> None:
    client, _ = empty_client
    response = client.get("/api/catalog")
    assert response.status_code == 200
    assert response.get_json() == {"products": {"product-1": 12_500.0, "product-2": 7_000.0}}
