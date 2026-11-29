from __future__ import annotations

import pytest

from shared.base64_codec import Base64DecodeError, decode_base64, encode_base64
from shared.profiles import load_profile


@pytest.mark.parametrize(
    ("name", "degree", "modulus_count"),
    [("balanced", 8192, 4), ("deeper", 16384, 5)],
)
def test_profile_files_are_valid(name: str, degree: int, modulus_count: int) -> None:
    profile = load_profile(name)
    assert profile.name == name
    assert profile.poly_modulus_degree == degree
    assert len(profile.qi_sizes) == modulus_count
    assert profile.security_bits == 128


def test_base64_round_trip_is_canonical() -> None:
    raw = b"\x00\x01ciphertext\xff"
    assert decode_base64(encode_base64(raw)) == raw


@pytest.mark.parametrize("invalid", ["", "not base64!", "YQ", "YQ===", "YWJj\n"])
def test_base64_rejects_invalid_or_noncanonical_values(invalid: str) -> None:
    with pytest.raises(Base64DecodeError):
        decode_base64(invalid)
