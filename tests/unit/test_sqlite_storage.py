from __future__ import annotations

import pytest

from backend.app import create_app
from backend.main import build_dependencies
from backend.routes.dependencies import AccountExistsError, AccountNotFoundError
from shared.crypto import MONEY_ABSOLUTE_TOLERANCE, CkksEngine


def _decrypt(engine: CkksEngine, ciphertext) -> float:
    return float(engine.decrypt(ciphertext)[0])


def _activate(dependencies, engine: CkksEngine, user_id: str = "alice"):
    server_engine = dependencies.keystore.save(user_id, engine.export_public_artifacts())
    zero = server_engine.deserialize_ciphertext(engine.serialize_ciphertext(engine.encrypt(0.0)))
    dependencies.storage.create_account(user_id, zero)
    return server_engine


def test_storage_survives_restart(tmp_path, client_engine: CkksEngine) -> None:
    dependencies = build_dependencies(tmp_path)
    server_engine = _activate(dependencies, client_engine)
    storage = dependencies.storage
    balance = server_engine.deserialize_ciphertext(
        client_engine.serialize_ciphertext(client_engine.encrypt(500.0))
    )
    storage.save_balance("alice", balance)
    transaction_id = storage.commit_transaction(
        "alice",
        balance,
        server_engine.deserialize_ciphertext(
            client_engine.serialize_ciphertext(client_engine.encrypt([1.0, 2.0, 0.0]))
        ),
        server_engine.deserialize_ciphertext(
            client_engine.serialize_ciphertext(client_engine.encrypt(25.0))
        ),
    )

    restarted = build_dependencies(tmp_path).storage
    reloaded = restarted.load_balance("alice")
    restored = client_engine.deserialize_ciphertext(
        server_engine.serialize_ciphertext(reloaded)
    )
    assert _decrypt(client_engine, restored) == pytest.approx(500.0, abs=MONEY_ABSOLUTE_TOLERANCE)
    history = restarted.list_transactions("alice")
    assert [item.transaction_id for item in history] == [transaction_id]


def test_storage_errors(tmp_path, client_engine: CkksEngine) -> None:
    dependencies = build_dependencies(tmp_path)
    _activate(dependencies, client_engine)
    with pytest.raises(AccountExistsError):
        dependencies.storage.create_account("alice", dependencies.storage.load_balance("alice"))
    with pytest.raises(AccountNotFoundError):
        dependencies.storage.load_balance("bob")
    with pytest.raises(AccountNotFoundError):
        dependencies.storage.list_transactions("bob")


def test_full_http_flow_on_sqlite(tmp_path, client_engine: CkksEngine) -> None:
    client = create_app(build_dependencies(tmp_path), testing=True).test_client()
    public = client_engine.export_public_artifacts()
    encrypt_b64 = lambda value: client_engine.serialize_ciphertext(client_engine.encrypt(value))
    response = client.post(
        "/api/activate",
        json={
            "user_id": "alice",
            "profile_name": public.profile_name,
            "format_version": public.format_version,
            "context_b64": public.context_b64,
            "public_key_b64": public.public_key_b64,
            "relin_key_b64": public.relin_key_b64,
            "initial_balance_ct_b64": encrypt_b64(0.0),
        },
    )
    assert response.status_code == 201
    assert client.post(
        "/api/topup", json={"user_id": "alice", "amount_ct_b64": encrypt_b64(100_000.0)}
    ).status_code == 200
    response = client.post(
        "/api/transact",
        json={
            "user_id": "alice",
            "product_id": "product-1",
            "discount_code": "both-10-500",
            "quantity_ct_b64": encrypt_b64(2.0),
            "metadata_ct_b64": encrypt_b64([1.0, 2.0, 3.0]),
        },
    )
    assert response.status_code == 200

    restarted = create_app(build_dependencies(tmp_path), testing=True).test_client()
    balance_b64 = restarted.get("/api/balance/alice").get_json()["balance_ct_b64"]
    balance = client_engine.decrypt(client_engine.deserialize_ciphertext(balance_b64))[0]
    assert balance == pytest.approx(78_000.0, abs=MONEY_ABSOLUTE_TOLERANCE)
    assert len(restarted.get("/api/transactions/alice").get_json()["transactions"]) == 1


def test_ciphertext_level_survives_serialization(client_engine: CkksEngine) -> None:
    from backend.evaluator import evaluate_transaction

    result = evaluate_transaction(
        client_engine,
        client_engine.encrypt(100_000.0),
        client_engine.encrypt(2.0),
        unit_price=12_500.0,
        percent_discount=0.1,
        fixed_discount=500.0,
    )
    restored = client_engine.deserialize_ciphertext(
        client_engine.serialize_ciphertext(result.updated_balance)
    )
    assert restored.mod_level == result.updated_balance.mod_level == 2
    fresh = client_engine.deserialize_ciphertext(
        client_engine.serialize_ciphertext(client_engine.encrypt(1.0))
    )
    assert fresh.mod_level == 0


def test_consecutive_transactions_over_http(tmp_path, client_engine: CkksEngine) -> None:
    client = create_app(build_dependencies(tmp_path), testing=True).test_client()
    public = client_engine.export_public_artifacts()
    encrypt_b64 = lambda value: client_engine.serialize_ciphertext(client_engine.encrypt(value))
    client.post(
        "/api/activate",
        json={
            "user_id": "alice",
            "profile_name": public.profile_name,
            "format_version": public.format_version,
            "context_b64": public.context_b64,
            "public_key_b64": public.public_key_b64,
            "relin_key_b64": public.relin_key_b64,
            "initial_balance_ct_b64": encrypt_b64(0.0),
        },
    )
    client.post("/api/topup", json={"user_id": "alice", "amount_ct_b64": encrypt_b64(100_000.0)})
    expected = 100_000.0
    for quantity in (2.0, 20.0, 1.0):
        response = client.post(
            "/api/transact",
            json={
                "user_id": "alice",
                "product_id": "product-1",
                "discount_code": "both-10-500",
                "quantity_ct_b64": encrypt_b64(quantity),
                "metadata_ct_b64": encrypt_b64([1.0, quantity, 3.0]),
            },
        )
        assert response.status_code == 200, response.get_json()
        expected -= 12_500.0 * quantity * 0.9 - 500.0
        client.post("/api/topup", json={"user_id": "alice", "amount_ct_b64": encrypt_b64(10.5)})
        expected += 10.5
    balance_b64 = client.get("/api/balance/alice").get_json()["balance_ct_b64"]
    balance = client_engine.decrypt(client_engine.deserialize_ciphertext(balance_b64))[0]
    assert balance == pytest.approx(expected, abs=MONEY_ABSOLUTE_TOLERANCE)
