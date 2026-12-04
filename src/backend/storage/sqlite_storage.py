"""SQLite storage for encrypted balances and transaction history."""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from Pyfhel import PyCtxt

from backend.routes.dependencies import (
    AccountExistsError,
    AccountNotFoundError,
    KeyStore,
    StoredTransaction,
)


SCHEMA_PATH = Path(__file__).with_name("schema.sql")


class SqliteStorage:
    def __init__(self, db_path: Path, keystore: KeyStore) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.keystore = keystore
        with closing(self._connect()) as connection, connection:
            connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _serialize(self, user_id: str, ciphertext: PyCtxt) -> str:
        return self.keystore.load_engine(user_id).serialize_ciphertext(ciphertext)

    def _deserialize(self, user_id: str, ciphertext_b64: str) -> PyCtxt:
        return self.keystore.load_engine(user_id).deserialize_ciphertext(ciphertext_b64)

    def create_account(self, user_id: str, balance: PyCtxt) -> None:
        balance_b64 = self._serialize(user_id, balance)
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    "INSERT INTO accounts (user_id, balance_ct_b64) VALUES (?, ?)",
                    (user_id, balance_b64),
                )
        except sqlite3.IntegrityError as exc:
            raise AccountExistsError(user_id) from exc

    def load_balance(self, user_id: str) -> PyCtxt:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT balance_ct_b64 FROM accounts WHERE user_id = ?", (user_id,)
            ).fetchone()
        if row is None:
            raise AccountNotFoundError(user_id)
        return self._deserialize(user_id, row[0])

    def save_balance(self, user_id: str, balance: PyCtxt) -> None:
        balance_b64 = self._serialize(user_id, balance)
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                "UPDATE accounts SET balance_ct_b64 = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE user_id = ?",
                (balance_b64, user_id),
            )
            if cursor.rowcount == 0:
                raise AccountNotFoundError(user_id)

    def commit_transaction(
        self, user_id: str, balance: PyCtxt, metadata: PyCtxt, bill: PyCtxt
    ) -> str:
        transaction_id = str(uuid.uuid4())
        balance_b64 = self._serialize(user_id, balance)
        metadata_b64 = self._serialize(user_id, metadata)
        bill_b64 = self._serialize(user_id, bill)
        # balance update and history row commit together or not at all
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                "UPDATE accounts SET balance_ct_b64 = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE user_id = ?",
                (balance_b64, user_id),
            )
            if cursor.rowcount == 0:
                raise AccountNotFoundError(user_id)
            connection.execute(
                "INSERT INTO transactions (transaction_id, user_id, metadata_ct_b64, bill_ct_b64) "
                "VALUES (?, ?, ?, ?)",
                (transaction_id, user_id, metadata_b64, bill_b64),
            )
        return transaction_id

    def list_transactions(self, user_id: str) -> list[StoredTransaction]:
        with closing(self._connect()) as connection:
            exists = connection.execute(
                "SELECT 1 FROM accounts WHERE user_id = ?", (user_id,)
            ).fetchone()
            if exists is None:
                raise AccountNotFoundError(user_id)
            rows = connection.execute(
                "SELECT transaction_id, metadata_ct_b64, bill_ct_b64 FROM transactions "
                "WHERE user_id = ? ORDER BY sequence",
                (user_id,),
            ).fetchall()
        return [
            StoredTransaction(
                transaction_id=row[0],
                metadata=self._deserialize(user_id, row[1]),
                bill=self._deserialize(user_id, row[2]),
            )
            for row in rows
        ]
