"""Temporary collaborators for route development before A/C modules are merged."""

from __future__ import annotations
from dataclasses import dataclass, field
from Pyfhel import PyCtxt
from shared.crypto import CkksEngine, PublicArtifacts
from .dependencies import (
    AccountExistsError,
    AccountNotFoundError,
    CatalogEntry,
    CatalogNotFoundError,
    StoredTransaction,
)


@dataclass(slots=True)
class MockKeyStore:
    engines: dict[str, CkksEngine]

    def load_engine(self, user_id: str) -> CkksEngine:
        # TODO: masih mock
        try:
            return self.engines[user_id]
        except KeyError as exc:
            raise AccountNotFoundError(user_id) from exc

    def save(self, user_id: str, artifacts: PublicArtifacts) -> CkksEngine:
        if user_id in self.engines:
            raise AccountExistsError(user_id)
        engine = CkksEngine.from_public_artifacts(artifacts)
        self.engines[user_id] = engine
        return engine

    def delete(self, user_id: str) -> None:
        self.engines.pop(user_id, None)


class MockCatalog:
    def prices(self) -> dict[str, float]:
        return {"product-1": 12_500.0, "product-2": 7_000.0}

    def lookup(self, product_id: str, discount_code: str | None) -> CatalogEntry:
        # TODO: masih mock
        prices = {"product-1": 12_500.0, "product-2": 7_000.0}
        if product_id not in prices:
            raise CatalogNotFoundError(product_id)
        price = prices[product_id]
        if discount_code is None:
            return CatalogEntry(price, 0.0, 0.0)
        if discount_code == "percent-20":
            return CatalogEntry(price, 0.2, 0.0)
        if discount_code == "fixed-250":
            return CatalogEntry(price, 0.0, 250.0)
        if discount_code == "both-10-500":
            return CatalogEntry(price, 0.1, 500.0)
        raise CatalogNotFoundError(discount_code)


@dataclass(slots=True)
class MockStorage:
    balances: dict[str, PyCtxt]
    history: list[dict[str, object]] = field(default_factory=list)

    def create_account(self, user_id: str, balance: PyCtxt) -> None:
        if user_id in self.balances:
            raise AccountExistsError(user_id)
        self.balances[user_id] = balance

    def list_transactions(self, user_id: str) -> list[StoredTransaction]:
        if user_id not in self.balances:
            raise AccountNotFoundError(user_id)
        return [
            StoredTransaction(
                str(entry["transaction_id"]), entry["metadata"], entry["bill"]
            )
            for entry in self.history
            if entry["user_id"] == user_id
        ]

    def load_balance(self, user_id: str) -> PyCtxt:
        # TODO: masih mock
        try:
            return self.balances[user_id]
        except KeyError as exc:
            raise AccountNotFoundError(user_id) from exc

    def save_balance(self, user_id: str, balance: PyCtxt) -> None:
        # TODO: masih mock
        if user_id not in self.balances:
            raise AccountNotFoundError(user_id)
        self.balances[user_id] = balance

    def commit_transaction(
        self,
        user_id: str,
        balance: PyCtxt,
        metadata: PyCtxt,
        bill: PyCtxt,
    ) -> str:
        # TODO: masih mock
        if user_id not in self.balances:
            raise AccountNotFoundError(user_id)
        transaction_id = f"mock-transaction-{len(self.history) + 1:03d}"
        self.balances[user_id] = balance
        self.history.append(
            {
                "transaction_id": transaction_id,
                "user_id": user_id,
                "metadata": metadata,
                "bill": bill,
            }
        )
        return transaction_id
