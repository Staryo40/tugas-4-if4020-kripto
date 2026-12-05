"""U09: evaluate a bill with a relinearization key taken from a different key pair."""

from __future__ import annotations

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE, CkksEngine, PublicArtifacts
from backend.evaluator import evaluate_bill
from shared.profiles import load_profile


PRICE, QUANTITY, PERCENT, FIXED = 12_500.0, 2.0, 0.1, 500.0
REFERENCE = PRICE * QUANTITY * (1 - PERCENT) - FIXED


def _bill(server: CkksEngine, client: CkksEngine) -> dict:
    quantity = server.deserialize_ciphertext(client.serialize_ciphertext(client.encrypt(QUANTITY)))
    try:
        bill = evaluate_bill(server, quantity, unit_price=PRICE,
                             percent_discount=PERCENT, fixed_discount=FIXED).bill
    except (RuntimeError, ValueError) as exc:
        return {"rejected": True, "type": type(exc).__name__, "message": str(exc)}
    value = float(client.decrypt(client.deserialize_ciphertext(server.serialize_ciphertext(bill)))[0])
    return {"rejected": False, "decrypted": value, "absolute_error": abs(value - REFERENCE)}


def test_u09_relinearization_key_from_another_key_pair(record) -> None:
    profile = load_profile("balanced")
    owner = CkksEngine.generate_client(profile)
    stranger = CkksEngine.generate_client(profile)
    correct = owner.export_public_artifacts()
    mixed = PublicArtifacts(
        profile_name=correct.profile_name,
        format_version=correct.format_version,
        context_b64=correct.context_b64,
        public_key_b64=correct.public_key_b64,
        relin_key_b64=stranger.export_public_artifacts().relin_key_b64,
    )

    control = _bill(CkksEngine.from_public_artifacts(correct), owner)
    wrong = _bill(CkksEngine.from_public_artifacts(mixed), owner)

    record(
        "U09",
        input={"profile": "balanced", "unit_price": PRICE, "quantity": QUANTITY,
               "percent_discount": PERCENT, "fixed_discount": FIXED},
        steps=["Generate two key pairs on the client",
               "Server context A: the owner's public key and relinearization key",
               "Server context B: the owner's public key with the other pair's relinearization key",
               "Evaluate the same bill in both contexts and decrypt with the owner's secret key"],
        expected={"reference_bill": REFERENCE,
                  "correct_key": "matches the reference",
                  "wrong_key": "library rejection or a result far from the reference"},
        actual={"correct_relin_key": control, "wrong_relin_key": wrong},
    )

    assert not control["rejected"] and control["absolute_error"] <= MONEY_ABSOLUTE_TOLERANCE
    assert wrong["rejected"] or wrong["absolute_error"] > MONEY_ABSOLUTE_TOLERANCE
