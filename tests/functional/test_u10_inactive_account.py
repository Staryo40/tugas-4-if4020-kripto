"""U10: valid client requests for an account that has never activated."""

import pytest

from frontend.client import ApiError


def test_u10_inactive_account(system, record):
    device = system.device("first")
    user = "inactive"
    device.generate_keys(user, "balanced")
    calls = [
        (device.check_balance, (user,)),
        (device.topup, (user, 5000)),
        (device.transact, (user, "product-2", None, 1)),
    ]
    outcomes = {}
    for call, args in calls:
        with pytest.raises(ApiError) as error:
            call(*args)
        assert error.value.status == 404
        outcomes[call.__name__] = {"status": error.value.status, "message": error.value.message}

    record(
        "U10",
        input={"user_id": user, "profile": "balanced", "topup": 5000, "purchase": "product-2 x1"},
        steps=["Generate keys locally", "Call CheckBalance, Topup and Transact before activation"],
        expected={"status_for_each_service": 404},
        actual=outcomes,
    )
