"""Strict RFC 4648 Base64 conversion used by every JSON payload."""

from __future__ import annotations

import base64
import binascii


DEFAULT_MAX_DECODED_BYTES = 64 * 1024 * 1024


class Base64DecodeError(ValueError):
    """Raised when an API value is not canonical standard Base64."""


def encode_base64(binary: bytes) -> str:
    return base64.b64encode(binary).decode("ascii")


def decode_base64(
    encoded: str, *, max_decoded_bytes: int = DEFAULT_MAX_DECODED_BYTES
) -> bytes:
    if not isinstance(encoded, str) or not encoded:
        raise Base64DecodeError("Expected a non-empty Base64 string")
    if len(encoded) > ((max_decoded_bytes + 2) // 3) * 4:
        raise Base64DecodeError("Base64 value exceeds the configured size limit")
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise Base64DecodeError("Invalid standard Base64") from exc
    if len(decoded) > max_decoded_bytes:
        raise Base64DecodeError("Decoded value exceeds the configured size limit")
    if encode_base64(decoded) != encoded:
        raise Base64DecodeError("Base64 value is not in canonical form")
    return decoded
