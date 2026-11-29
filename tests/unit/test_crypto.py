from __future__ import annotations

import numpy as np
import pytest

import shared.crypto as crypto_module
from shared.crypto import CkksEngine, MONEY_ABSOLUTE_TOLERANCE, PublicArtifacts
from shared.profiles import load_profile


def test_public_server_context_round_trips_without_secret_key(
    client_engine: CkksEngine, server_engine: CkksEngine
) -> None:
    assert client_engine.has_secret_key
    assert server_engine.has_public_key
    assert server_engine.has_relin_key
    assert not server_engine.has_secret_key

    client_ciphertext = client_engine.encrypt([12.5, -3.25])
    server_ciphertext = server_engine.deserialize_ciphertext(
        client_engine.serialize_ciphertext(client_ciphertext)
    )
    returned = server_engine.serialize_ciphertext(server_ciphertext)
    decoded = client_engine.decrypt(client_engine.deserialize_ciphertext(returned))
    np.testing.assert_allclose(decoded[:2], [12.5, -3.25], atol=1e-5, rtol=0)

    with pytest.raises(PermissionError):
        server_engine.decrypt(server_ciphertext)


def test_exported_client_artifacts_restore_the_same_account(
    client_engine: CkksEngine,
) -> None:
    public = client_engine.export_public_artifacts()
    secret = client_engine.export_secret_artifacts()
    restored = CkksEngine.from_client_artifacts(public, secret)
    original = client_engine.encrypt(4321.25)
    reloaded = restored.deserialize_ciphertext(
        client_engine.serialize_ciphertext(original)
    )
    assert float(restored.decrypt(reloaded)[0]) == pytest.approx(4321.25, abs=1e-4)


def test_loaded_context_must_match_declared_profile(
    client_engine: CkksEngine,
) -> None:
    artifacts = client_engine.export_public_artifacts()
    mislabeled = PublicArtifacts(
        profile_name="deeper",
        format_version=artifacts.format_version,
        context_b64=artifacts.context_b64,
        public_key_b64=artifacts.public_key_b64,
        relin_key_b64=artifacts.relin_key_b64,
    )
    with pytest.raises(ValueError, match="polynomial degree"):
        CkksEngine.from_public_artifacts(mislabeled)


def test_profile_slot_capacities_are_exposed() -> None:
    expected = {"balanced": 4096, "deeper": 8192}
    for profile_name, slot_count in expected.items():
        engine = CkksEngine.generate_client(load_profile(profile_name))
        assert engine.slot_count == slot_count
        with pytest.raises(ValueError, match="capacity"):
            engine.encrypt([0.0] * (slot_count + 1))


def test_rejected_pyfhel_context_does_not_generate_keys(monkeypatch) -> None:
    class RejectedPyfhel:
        def contextGen(self, **_kwargs):
            return "error: invalid parameters"

        def keyGen(self):
            raise AssertionError("keyGen must not run for a rejected context")

    monkeypatch.setattr(crypto_module, "Pyfhel", RejectedPyfhel)
    with pytest.raises(ValueError, match="rejected CKKS profile"):
        CkksEngine.generate_client(load_profile("balanced"))


def test_two_slot_simd_works_on_both_profiles() -> None:
    for profile_name in ("balanced", "deeper"):
        client = CkksEngine.generate_client(load_profile(profile_name))
        server = CkksEngine.from_public_artifacts(client.export_public_artifacts())
        quantities = server.deserialize_ciphertext(
            client.serialize_ciphertext(client.encrypt([1.0, 2.0]))
        )
        prices = server.encrypt([12_500.0, 7_000.0])
        factors = server.encrypt([1.0, 0.8])
        fixed = server.encrypt([0.0, 250.0])
        subtotals = server.multiply_relinearize_rescale(prices, quantities)
        discounted = server.multiply_relinearize_rescale(subtotals, factors)
        bills = server.subtract_aligned(discounted, fixed)
        decrypted = client.decrypt(
            client.deserialize_ciphertext(server.serialize_ciphertext(bills))
        )
        assert list(decrypted[:2]) == pytest.approx(
            [12_500.0, 10_950.0], abs=MONEY_ABSOLUTE_TOLERANCE
        )


def test_required_transaction_works_on_both_profiles() -> None:
    for profile_name in ("balanced", "deeper"):
        client = CkksEngine.generate_client(load_profile(profile_name))
        server = CkksEngine.from_public_artifacts(client.export_public_artifacts())
        quantity = server.deserialize_ciphertext(
            client.serialize_ciphertext(client.encrypt(2.0))
        )
        first = server.multiply_relinearize_rescale(server.encrypt(12_500.0), quantity)
        second = server.multiply_relinearize_rescale(first, server.encrypt(0.9))
        bill = server.subtract_aligned(second, server.encrypt(500.0))
        decoded = client.decrypt(
            client.deserialize_ciphertext(server.serialize_ciphertext(bill))
        )
        assert decoded[0] == pytest.approx(
            22_000.0, abs=MONEY_ABSOLUTE_TOLERANCE
        )


def test_wrong_relinearization_key_is_not_silently_accepted_as_correct(
    client_engine: CkksEngine,
) -> None:
    other_client = CkksEngine.generate_client(load_profile("balanced"))
    correct = client_engine.export_public_artifacts()
    wrong = other_client.export_public_artifacts()
    mixed = PublicArtifacts(
        profile_name=correct.profile_name,
        format_version=correct.format_version,
        context_b64=correct.context_b64,
        public_key_b64=correct.public_key_b64,
        relin_key_b64=wrong.relin_key_b64,
    )
    mixed_server = CkksEngine.from_public_artifacts(mixed)
    left = mixed_server.deserialize_ciphertext(
        client_engine.serialize_ciphertext(client_engine.encrypt(3.0))
    )
    right = mixed_server.deserialize_ciphertext(
        client_engine.serialize_ciphertext(client_engine.encrypt(4.0))
    )

    try:
        product = mixed_server.multiply_relinearize_rescale(left, right)
        returned = client_engine.deserialize_ciphertext(
            mixed_server.serialize_ciphertext(product)
        )
        value = float(client_engine.decrypt(returned)[0])
    except (RuntimeError, ValueError):
        return
    assert not np.isclose(value, 12.0, atol=0.1, rtol=0)
