from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol
from Pyfhel import PyCtxt
from backend.catalog import CatalogEntry, CatalogNotFoundError
from shared.crypto import CkksEngine, PublicArtifacts


class AccountNotFoundError(LookupError):
    pass


class AccountExistsError(LookupError):
    pass


@dataclass(frozen=True, slots=True)
class StoredTransaction:
    transaction_id: str
    metadata: PyCtxt
    bill: PyCtxt


class KeyStore(Protocol):
    def load_engine(self, user_id: str) -> CkksEngine: ...

    def save(self, user_id: str, artifacts: PublicArtifacts) -> CkksEngine: ...

    def delete(self, user_id: str) -> None: ...


class Catalog(Protocol):
    def prices(self) -> dict[str, float]: ...

    def lookup(self, product_id: str, discount_code: str | None) -> CatalogEntry: ...


class Storage(Protocol):
    def create_account(self, user_id: str, balance: PyCtxt) -> None: ...

    def list_transactions(self, user_id: str) -> list[StoredTransaction]: ...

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
