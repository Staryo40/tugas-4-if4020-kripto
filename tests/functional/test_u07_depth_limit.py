"""U07: chain ciphertext multiplications until the modulus chain runs out, without bootstrapping."""

from __future__ import annotations

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE, CkksEngine
from shared.profiles import load_profile


FACTOR = 1.5
MAX_ATTEMPTS = 8


@pytest.mark.parametrize("profile", ["balanced", "deeper"])
def test_u07_multiplicative_depth_limit(record, profile) -> None:
    client = CkksEngine.generate_client(load_profile(profile))
    server = CkksEngine.from_public_artifacts(client.export_public_artifacts())

    def fresh(value: float):
        return server.deserialize_ciphertext(client.serialize_ciphertext(client.encrypt(value)))

    def decrypt(ciphertext) -> float:
        return float(client.decrypt(client.deserialize_ciphertext(server.serialize_ciphertext(ciphertext)))[0])

    value = fresh(FACTOR)
    stages = [{"multiplications": 0, **server.ciphertext_state(value),
               "reference": FACTOR, "decrypted": decrypt(value)}]
    failure = None
    for count in range(1, MAX_ATTEMPTS + 1):
        try:
            value = server.multiply_relinearize_rescale(value, fresh(FACTOR))
        except (RuntimeError, ValueError) as exc:
            failure = {"at_multiplication": count, "type": type(exc).__name__, "message": str(exc)}
            break
        reference = FACTOR ** (count + 1)
        decrypted = decrypt(value)
        stages.append({"multiplications": count, **server.ciphertext_state(value),
                       "reference": reference, "decrypted": decrypted,
                       "absolute_error": abs(decrypted - reference)})

    record(
        f"U07-{profile}",
        input={"profile": profile, "qi_sizes": list(server.profile.qi_sizes),
               "factor": FACTOR, "max_attempts": MAX_ATTEMPTS},
        steps=["Encrypt 1.5 on the client and move it to a public-key-only server context",
               "Repeatedly multiply by a fresh encryption of 1.5, then relinearize and rescale",
               "Record level, scale and decrypted value after each stage until the library refuses"],
        expected={"successful_multiplications": server.max_mod_level,
                  "then": "library refuses the next rescale"},
        actual={"stages": stages, "failure": failure},
    )

    completed = len(stages) - 1
    assert completed == server.max_mod_level
    assert failure is not None
    assert [stage["mod_level"] for stage in stages] == list(range(completed + 1))
    assert all(stage.get("absolute_error", 0) <= MONEY_ABSOLUTE_TOLERANCE for stage in stages)
