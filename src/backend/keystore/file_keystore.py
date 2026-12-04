"""Per-user storage of public CKKS artifacts (context, public key, relinearization key)."""

from __future__ import annotations

import json
import shutil
import threading
from pathlib import Path

from shared.base64_codec import decode_base64, encode_base64
from shared.crypto import CkksEngine, PublicArtifacts
from shared.schemas import IDENTIFIER_PATTERN

from backend.routes.dependencies import AccountExistsError, AccountNotFoundError


CONTEXT_FILE = "context.bin"
PUBLIC_KEY_FILE = "public.key"
RELIN_KEY_FILE = "relin.key"
MANIFEST_FILE = "manifest.json"


class FileKeyStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._engines: dict[str, CkksEngine] = {}
        self._lock = threading.Lock()

    def _user_dir(self, user_id: str) -> Path:
        if not IDENTIFIER_PATTERN.fullmatch(user_id):
            raise ValueError("Invalid user_id")
        return self.root / user_id

    def exists(self, user_id: str) -> bool:
        return (self._user_dir(user_id) / MANIFEST_FILE).is_file()

    def save(self, user_id: str, artifacts: PublicArtifacts) -> CkksEngine:
        """Validate the artifacts, then persist them; returns the loaded server engine."""

        engine = CkksEngine.from_public_artifacts(artifacts)
        with self._lock:
            target = self._user_dir(user_id)
            if target.exists():
                raise AccountExistsError(user_id)
            staging = self.root / f".{user_id}.tmp"
            shutil.rmtree(staging, ignore_errors=True)
            staging.mkdir()
            (staging / CONTEXT_FILE).write_bytes(decode_base64(artifacts.context_b64))
            (staging / PUBLIC_KEY_FILE).write_bytes(decode_base64(artifacts.public_key_b64))
            (staging / RELIN_KEY_FILE).write_bytes(decode_base64(artifacts.relin_key_b64))
            # manifest is written last so a half-written folder never counts as an account
            (staging / MANIFEST_FILE).write_text(
                json.dumps(
                    {
                        "user_id": user_id,
                        "profile_name": artifacts.profile_name,
                        "format_version": artifacts.format_version,
                    }
                ),
                encoding="utf-8",
            )
            staging.rename(target)
            self._engines[user_id] = engine
        return engine

    def delete(self, user_id: str) -> None:
        with self._lock:
            self._engines.pop(user_id, None)
            shutil.rmtree(self._user_dir(user_id), ignore_errors=True)

    def load_artifacts(self, user_id: str) -> PublicArtifacts:
        directory = self._user_dir(user_id)
        manifest_path = directory / MANIFEST_FILE
        if not manifest_path.is_file():
            raise AccountNotFoundError(user_id)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        return PublicArtifacts(
            profile_name=manifest["profile_name"],
            format_version=int(manifest["format_version"]),
            context_b64=encode_base64((directory / CONTEXT_FILE).read_bytes()),
            public_key_b64=encode_base64((directory / PUBLIC_KEY_FILE).read_bytes()),
            relin_key_b64=encode_base64((directory / RELIN_KEY_FILE).read_bytes()),
        )

    def load_engine(self, user_id: str) -> CkksEngine:
        with self._lock:
            cached = self._engines.get(user_id)
        if cached is not None:
            return cached
        engine = CkksEngine.from_public_artifacts(self.load_artifacts(user_id))
        with self._lock:
            self._engines[user_id] = engine
        return engine
