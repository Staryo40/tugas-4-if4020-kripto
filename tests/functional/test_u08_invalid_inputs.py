"""U08: reject malformed requests and distinguish them from valid CKKS arithmetic."""

from base64 import b64encode

import pytest

from shared.crypto import MONEY_ABSOLUTE_TOLERANCE


def test_u08_invalid_inputs(system, record):
    device = system.device("first")
    user = "alice"
    device.generate_keys(user, "balanced")
    device.activate(user)
    device.topup(user, 50_000)
    device.transact(user, "product-2", None, 1)

    balance_before = device.api.check_balance(user)
    history_before = device.api.get_transactions(user)
    bad_amounts = {
        "wrong field type": 10,
        "invalid Base64": "not base64!",
        "unloadable binary": b64encode(b"not a ciphertext").decode("ascii"),
    }
    requests = {
        "malformed JSON": {"data": "{", "content_type": "application/json"},
        **{case: {"json": {"user_id": user, "amount_ct_b64": value}}
           for case, value in bad_amounts.items()},
    }
    outcomes = {}
    for case, body in requests.items():
        response = system.server.post("/api/topup", **body)
        assert response.status_code == 400, case
        assert device.api.check_balance(user) == balance_before, case
        assert device.api.get_transactions(user) == history_before, case
        outcomes[case] = {"status": response.status_code, "message": response.json["error"]["message"]}

    # Separately exercise a well-formed change using CKKS addition on local test data.
    engine = device.keys.load(user)
    original = engine.encrypt(10)
    adjusted = engine.add_aligned(original, engine.encrypt(1))
    encoded = engine.serialize_ciphertext(adjusted)
    assert encoded != engine.serialize_ciphertext(original)
    decoded = float(engine.decrypt(engine.deserialize_ciphertext(encoded))[0])
    assert decoded == pytest.approx(11, abs=MONEY_ABSOLUTE_TOLERANCE)
    record(
        "U08",
        input={"profile": "balanced", "endpoint": "/api/topup", "cases": list(requests)},
        steps=["Activate, top up and buy once", "Compare balance and history after each rejection",
               "Separately add encrypted 1 to encrypted 10, serialize, reload and decrypt"],
        expected={"invalid_status": 400, "balance_and_history_unchanged": True, "local_sum": 11},
        actual={"rejections": outcomes, "balance_and_history_unchanged": True, "local_sum_raw": decoded},
    )
