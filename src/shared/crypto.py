"""Thin, explicit Pyfhel wrapper for client and public-only server contexts."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
from typing import Iterable

import numpy as np
from Pyfhel import PyCtxt, Pyfhel

from .base64_codec import decode_base64, encode_base64
from .profiles import CkksProfile, load_profile


SERIALIZATION_FORMAT_VERSION = 1
MONEY_ABSOLUTE_TOLERANCE = 0.25


@dataclass(frozen=True, slots=True)
class PublicArtifacts:
    profile_name: str
    format_version: int
    context_b64: str
    public_key_b64: str
    relin_key_b64: str


@dataclass(frozen=True, slots=True)
class SecretArtifacts:
    profile_name: str
    format_version: int
    secret_key_b64: str


@lru_cache(maxsize=None)
def _modulus_primes(profile: CkksProfile) -> tuple[int, ...]:
    # contexts loaded from bytes report no primes, but SEAL picks them deterministically
    he = Pyfhel()
    he.contextGen(
        scheme="CKKS",
        n=profile.poly_modulus_degree,
        scale=profile.scale,
        qi_sizes=list(profile.qi_sizes),
        sec=profile.security_bits,
    )
    return tuple(he.get_qi())


class CkksEngine:
    """Own a Pyfhel session and expose only operations needed by the project."""

    def __init__(self, pyfhel: Pyfhel, profile: CkksProfile) -> None:
        self._he = pyfhel
        self.profile = profile

    @classmethod
    def generate_client(cls, profile: CkksProfile) -> "CkksEngine":
        profile.validate()
        he = Pyfhel()
        validation_status = he.contextGen(
            scheme="CKKS",
            n=profile.poly_modulus_degree,
            scale=profile.scale,
            qi_sizes=list(profile.qi_sizes),
            sec=profile.security_bits,
        )
        if not str(validation_status).lower().startswith("success"):
            raise ValueError(f"Pyfhel rejected CKKS profile: {validation_status}")
        he.keyGen()
        he.relinKeyGen()
        return cls(he, profile)

    @classmethod
    def from_public_artifacts(cls, artifacts: PublicArtifacts) -> "CkksEngine":
        if artifacts.format_version != SERIALIZATION_FORMAT_VERSION:
            raise ValueError("Unsupported serialization format version")
        profile = load_profile(artifacts.profile_name)
        he = Pyfhel()
        he.from_bytes_context(decode_base64(artifacts.context_b64))
        he.from_bytes_public_key(decode_base64(artifacts.public_key_b64))
        he.from_bytes_relin_key(decode_base64(artifacts.relin_key_b64))
        engine = cls(he, profile)
        engine._validate_loaded_context()
        if engine.has_secret_key:
            raise ValueError("A server context must not contain a secret key")
        return engine

    @classmethod
    def from_client_artifacts(
        cls, public: PublicArtifacts, secret: SecretArtifacts
    ) -> "CkksEngine":
        if public.profile_name != secret.profile_name:
            raise ValueError("Public and secret artifacts use different profiles")
        if (
            public.format_version != SERIALIZATION_FORMAT_VERSION
            or secret.format_version != SERIALIZATION_FORMAT_VERSION
        ):
            raise ValueError("Unsupported serialization format version")
        profile = load_profile(public.profile_name)
        he = Pyfhel()
        he.from_bytes_context(decode_base64(public.context_b64))
        he.from_bytes_public_key(decode_base64(public.public_key_b64))
        he.from_bytes_relin_key(decode_base64(public.relin_key_b64))
        he.from_bytes_secret_key(decode_base64(secret.secret_key_b64))
        engine = cls(he, profile)
        engine._validate_loaded_context()
        if not (engine.has_secret_key and engine.has_public_key and engine.has_relin_key):
            raise ValueError("Client artifact bundle is incomplete")
        return engine

    def _validate_loaded_context(self) -> None:
        if self._he.scheme.name.lower() != "ckks":
            raise ValueError("Loaded context is not CKKS")
        if int(self._he.n) != self.profile.poly_modulus_degree:
            raise ValueError("Loaded context polynomial degree does not match profile")
        if tuple(int(bits) for bits in self._he.qi_sizes) != self.profile.qi_sizes:
            raise ValueError("Loaded context modulus chain does not match profile")
        if int(self._he.sec) != self.profile.security_bits:
            raise ValueError("Loaded context security level does not match profile")
        if not math.isclose(
            math.log2(float(self._he.scale)), self.profile.scale_bits, abs_tol=1e-9
        ):
            raise ValueError("Loaded context scale does not match profile")

    @property
    def has_secret_key(self) -> bool:
        return not self._he.is_secret_key_empty()

    @property
    def has_public_key(self) -> bool:
        return not self._he.is_public_key_empty()

    @property
    def has_relin_key(self) -> bool:
        return not self._he.is_relin_key_empty()

    @property
    def slot_count(self) -> int:
        return int(self._he.get_nSlots())

    def export_public_artifacts(self) -> PublicArtifacts:
        if not self.has_public_key or not self.has_relin_key:
            raise ValueError("Public and relinearization keys must exist before export")
        return PublicArtifacts(
            profile_name=self.profile.name,
            format_version=SERIALIZATION_FORMAT_VERSION,
            context_b64=encode_base64(self._he.to_bytes_context()),
            public_key_b64=encode_base64(self._he.to_bytes_public_key()),
            relin_key_b64=encode_base64(self._he.to_bytes_relin_key()),
        )

    def export_secret_artifacts(self) -> SecretArtifacts:
        if not self.has_secret_key:
            raise ValueError("This context has no secret key")
        return SecretArtifacts(
            profile_name=self.profile.name,
            format_version=SERIALIZATION_FORMAT_VERSION,
            secret_key_b64=encode_base64(self._he.to_bytes_secret_key()),
        )

    def encrypt(self, values: float | Iterable[float], scale: float | None = None) -> PyCtxt:
        if isinstance(values, (int, float)):
            vector = np.asarray([float(values)], dtype=np.float64)
        else:
            vector = np.asarray(list(values), dtype=np.float64)
        if vector.ndim != 1 or vector.size == 0 or not np.isfinite(vector).all():
            raise ValueError("CKKS input must be a finite, non-empty one-dimensional vector")
        if vector.size > self.slot_count:
            raise ValueError(
                f"CKKS vector has {vector.size} values but profile capacity is "
                f"{self.slot_count} slots"
            )
        if scale is None:
            return self._he.encryptFrac(vector)
        return self._he.encryptFrac(vector, scale=scale)

    def encrypt_factor_for(self, values: float | Iterable[float], other: PyCtxt) -> PyCtxt:
        """Encrypt a multiplier so `other * result`, once rescaled, lands exactly on the base scale."""
        # the rescale divides by this prime; matching it avoids Pyfhel rounding the scale later
        dropped_prime = _modulus_primes(self.profile)[-2 - int(other.mod_level)]
        return self.encrypt(values, scale=self.profile.scale * dropped_prime / other.scale)

    def decrypt(self, ciphertext: PyCtxt) -> np.ndarray:
        if not self.has_secret_key:
            raise PermissionError("The server context cannot decrypt ciphertext")
        return np.asarray(self._he.decryptFrac(ciphertext), dtype=np.float64)

    def serialize_ciphertext(self, ciphertext: PyCtxt) -> str:
        return encode_base64(ciphertext.to_bytes())

    def deserialize_ciphertext(self, ciphertext_b64: str) -> PyCtxt:
        ciphertext = PyCtxt(pyfhel=self._he, bytestring=decode_base64(ciphertext_b64))
        ciphertext.mod_level = self._actual_mod_level(ciphertext)
        return ciphertext

    def _actual_mod_level(self, ciphertext: PyCtxt) -> int:
        # Pyfhel resets mod_level to 0 on load; SEAL still knows the real level,
        # so count how many switches a copy can still take before the chain ends.
        probe = ciphertext.copy()
        remaining = 0
        while remaining <= self.max_mod_level:
            try:
                self._he.mod_switch_to_next(probe)
            except (RuntimeError, ValueError):
                break
            remaining += 1
        return self.max_mod_level - remaining

    @property
    def max_mod_level(self) -> int:
        return len(self.profile.qi_sizes) - 2

    def align(self, left: PyCtxt, right: PyCtxt) -> tuple[PyCtxt, PyCtxt]:
        aligned_left, aligned_right = self._he.align_mod_n_scale(
            left, right, copy_this=True, copy_other=True
        )
        return aligned_left, aligned_right

    def _match_levels(self, left: PyCtxt, right: PyCtxt) -> tuple[PyCtxt, PyCtxt]:
        left, right = left.copy(), right.copy()
        while left.mod_level < right.mod_level:
            self._he.mod_switch_to_next(left)
        while right.mod_level < left.mod_level:
            self._he.mod_switch_to_next(right)
        return left, right

    def add_aligned(self, left: PyCtxt, right: PyCtxt) -> PyCtxt:
        left_aligned, right_aligned = self.align(left, right)
        return self._he.add(left_aligned, right_aligned, in_new_ctxt=True)

    def subtract_aligned(self, left: PyCtxt, right: PyCtxt) -> PyCtxt:
        left_aligned, right_aligned = self.align(left, right)
        return self._he.sub(left_aligned, right_aligned, in_new_ctxt=True)

    def multiply_relinearize_rescale(self, left: PyCtxt, right: PyCtxt) -> PyCtxt:
        # only levels must match for a product, scales may differ
        left_aligned, right_aligned = self._match_levels(left, right)
        product = self._he.multiply(
            left_aligned,
            right_aligned,
            in_new_ctxt=True,
        )
        self._he.relinearize(product)
        self._he.rescale_to_next(product)
        return product

    @staticmethod
    def ciphertext_state(ciphertext: PyCtxt) -> dict[str, float | int]:
        return {
            "mod_level": int(ciphertext.mod_level),
            "scale": float(ciphertext.scale),
            "size": int(ciphertext.size()),
        }
