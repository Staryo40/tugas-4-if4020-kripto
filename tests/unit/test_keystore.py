from __future__ import annotations

from dataclasses import replace

import pytest

from backend.keystore import FileKeyStore
from backend.routes.dependencies import AccountExistsError, AccountNotFoundError
from shared.base64_codec import encode_base64
from shared.crypto import CkksEngine


def test_keystore_round_trip_survives_new_instance(tmp_path, client_engine: CkksEngine) -> None:
    artifacts = client_engine.export_public_artifacts()
    FileKeyStore(tmp_path).save("alice", artifacts)

    reloaded = FileKeyStore(tmp_path)
    engine = reloaded.load_engine("alice")
    assert not engine.has_secret_key
    assert reloaded.load_artifacts("alice") == artifacts

    ciphertext = engine.encrypt(42.0)
    restored = client_engine.deserialize_ciphertext(engine.serialize_ciphertext(ciphertext))
    assert client_engine.decrypt(restored)[0] == pytest.approx(42.0, abs=0.01)


def test_keystore_rejects_duplicate_and_unknown(tmp_path, client_engine: CkksEngine) -> None:
    store = FileKeyStore(tmp_path)
    store.save("alice", client_engine.export_public_artifacts())
    with pytest.raises(AccountExistsError):
        store.save("alice", client_engine.export_public_artifacts())
    with pytest.raises(AccountNotFoundError):
        store.load_engine("bob")


def test_keystore_rejects_unknown_format_version(tmp_path, client_engine: CkksEngine) -> None:
    artifacts = replace(client_engine.export_public_artifacts(), format_version=2)
    store = FileKeyStore(tmp_path)
    with pytest.raises(ValueError):
        store.save("alice", artifacts)
    assert not store.exists("alice")


def test_keystore_delete_removes_account(tmp_path, client_engine: CkksEngine) -> None:
    store = FileKeyStore(tmp_path)
    store.save("alice", client_engine.export_public_artifacts())
    store.delete("alice")
    assert not store.exists("alice")
    with pytest.raises(AccountNotFoundError):
        store.load_engine("alice")


def test_keystore_rejects_garbage_artifacts(tmp_path, client_engine: CkksEngine) -> None:
    artifacts = replace(
        client_engine.export_public_artifacts(), public_key_b64=encode_base64(b"not a key")
    )
    store = FileKeyStore(tmp_path)
    with pytest.raises(Exception):
        store.save("alice", artifacts)
    assert not store.exists("alice")
