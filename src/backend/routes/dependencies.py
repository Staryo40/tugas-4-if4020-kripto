from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol
from Pyfhel import PyCtxt
from shared.crypto import CkksEngine


class AccountNotFoundError(LookupError):
    pass


class CatalogNotFoundError(LookupError):
    pass


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    unit_price: float
    percent_discount: float
    fixed_discount: float


class KeyStore(Protocol):
    def load_engine(self, user_id: str) -> CkksEngine: ...


class Catalog(Protocol):
    def lookup(self, product_id: str, discount_code: str | None) -> CatalogEntry: ...


class Storage(Protocol):
    def load_balance(self, user_id: str) -> PyCtxt: ...

    def save_balance(self, user_id: str, balance: PyCtxt) -> None: ...

    def commit_transaction(
        self,
        user_id: str,
        balance: PyCtxt,
        metadata: PyCtxt,
        bill: PyCtxt,
    ) -> str: ...


@dataclass(frozen=True, slots=True)
class BackendDependencies:
    keystore: KeyStore
    catalog: Catalog
    storage: Storage
