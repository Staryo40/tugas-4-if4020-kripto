"""Loading and validation for CKKS parameter profiles."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


PROFILE_DIRECTORY = Path(__file__).resolve().parents[2] / "config" / "profiles"


@dataclass(frozen=True, slots=True)
class CkksProfile:
    name: str
    scheme: str
    poly_modulus_degree: int
    qi_sizes: tuple[int, ...]
    scale_bits: int
    security_bits: int

    @property
    def scale(self) -> float:
        return float(2**self.scale_bits)

    def validate(self) -> None:
        if self.scheme != "CKKS":
            raise ValueError("Only CKKS profiles are supported")
        if self.poly_modulus_degree < 4096 or (
            self.poly_modulus_degree & (self.poly_modulus_degree - 1)
        ):
            raise ValueError("poly_modulus_degree must be a power of two >= 4096")
        if len(self.qi_sizes) < 4:
            raise ValueError("At least four coefficient moduli are required")
        if any(bits < 20 or bits > 60 for bits in self.qi_sizes):
            raise ValueError("Each qi size must be between 20 and 60 bits")
        if not 20 <= self.scale_bits <= 50:
            raise ValueError("scale_bits must be between 20 and 50")
        if self.security_bits != 128:
            raise ValueError("This project requires the library's 128-bit security check")


def load_profile(name: str, directory: Path | None = None) -> CkksProfile:
    """Load a named profile without allowing path traversal."""

    if not name or not name.replace("_", "").replace("-", "").isalnum():
        raise ValueError("Invalid profile name")
    profile_path = (directory or PROFILE_DIRECTORY) / f"{name}.json"
    with profile_path.open("r", encoding="utf-8") as profile_file:
        raw = json.load(profile_file)
    required = {
        "name",
        "scheme",
        "poly_modulus_degree",
        "qi_sizes",
        "scale_bits",
        "security_bits",
    }
    if set(raw) != required:
        raise ValueError(f"Profile fields must be exactly {sorted(required)}")
    profile = CkksProfile(
        name=str(raw["name"]),
        scheme=str(raw["scheme"]),
        poly_modulus_degree=int(raw["poly_modulus_degree"]),
        qi_sizes=tuple(int(bits) for bits in raw["qi_sizes"]),
        scale_bits=int(raw["scale_bits"]),
        security_bits=int(raw["security_bits"]),
    )
    if profile.name != name:
        raise ValueError("Profile name does not match its filename")
    profile.validate()
    return profile
