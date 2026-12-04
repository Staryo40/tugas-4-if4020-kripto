"""Local storage, export and import of a user's CKKS parameters and keys."""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from pathlib import Path

from shared.base64_codec import decode_base64, encode_base64
from shared.crypto import SERIALIZATION_FORMAT_VERSION, CkksEngine, PublicArtifacts, SecretArtifacts
from shared.profiles import load_profile
from shared.schemas import IDENTIFIER_PATTERN


ACCOUNT_FILE = "account.json"
CONTEXT_FILE = "context.bin"
PUBLIC_KEY_FILE = "public.key"
RELIN_KEY_FILE = "relin.key"
SECRET_KEY_FILE = "secret.key"
KEY_FILES = (ACCOUNT_FILE, CONTEXT_FILE, PUBLIC_KEY_FILE, RELIN_KEY_FILE, SECRET_KEY_FILE)


class KeyManagerError(ValueError):
    pass


class KeyManager:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._engines: dict[str, CkksEngine] = {}

    def _user_dir(self, user_id: str) -> Path:
        if not isinstance(user_id, str) or not IDENTIFIER_PATTERN.fullmatch(user_id):
            raise KeyManagerError("user_id must be 1-64 letters, digits, '-' or '_'")
        return self.root / user_id

    def list_accounts(self) -> list[dict]:
        accounts = []
        for account_file in sorted(self.root.glob(f"*/{ACCOUNT_FILE}")):
            accounts.append(json.loads(account_file.read_text(encoding="utf-8")))
        return accounts

    def exists(self, user_id: str) -> bool:
        return (self._user_dir(user_id) / ACCOUNT_FILE).is_file()

    def generate(self, user_id: str, profile_name: str) -> CkksEngine:
        if self.exists(user_id):
            raise KeyManagerError(f"Keys for '{user_id}' already exist on this device")
        try:
            profile = load_profile(profile_name)
        except (OSError, ValueError) as exc:
            raise KeyManagerError(f"Unknown CKKS profile '{profile_name}'") from exc
        engine = CkksEngine.generate_client(profile)
        self._write(user_id, engine.export_public_artifacts(), engine.export_secret_artifacts())
        self._engines[user_id] = engine
        return engine

    def _write(self, user_id: str, public: PublicArtifacts, secret: SecretArtifacts) -> None:
        directory = self._user_dir(user_id)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / CONTEXT_FILE).write_bytes(decode_base64(public.context_b64))
        (directory / PUBLIC_KEY_FILE).write_bytes(decode_base64(public.public_key_b64))
        (directory / RELIN_KEY_FILE).write_bytes(decode_base64(public.relin_key_b64))
        (directory / SECRET_KEY_FILE).write_bytes(decode_base64(secret.secret_key_b64))
        (directory / ACCOUNT_FILE).write_text(
            json.dumps(
                {
                    "user_id": user_id,
                    "profile_name": public.profile_name,
                    "format_version": public.format_version,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    @staticmethod
    def _artifacts(account: dict, files: dict[str, bytes]) -> tuple[PublicArtifacts, SecretArtifacts]:
        profile_name = account["profile_name"]
        format_version = int(account["format_version"])
        public = PublicArtifacts(
            profile_name=profile_name,
            format_version=format_version,
            context_b64=encode_base64(files[CONTEXT_FILE]),
            public_key_b64=encode_base64(files[PUBLIC_KEY_FILE]),
            relin_key_b64=encode_base64(files[RELIN_KEY_FILE]),
        )
        secret = SecretArtifacts(
            profile_name=profile_name,
            format_version=format_version,
            secret_key_b64=encode_base64(files[SECRET_KEY_FILE]),
        )
        return public, secret

    def _read_files(self, user_id: str) -> tuple[dict, dict[str, bytes]]:
        directory = self._user_dir(user_id)
        if not (directory / ACCOUNT_FILE).is_file():
            raise KeyManagerError(f"No keys for '{user_id}' on this device")
        account = json.loads((directory / ACCOUNT_FILE).read_text(encoding="utf-8"))
        files = {name: (directory / name).read_bytes() for name in KEY_FILES if name != ACCOUNT_FILE}
        return account, files

    def load(self, user_id: str) -> CkksEngine:
        cached = self._engines.get(user_id)
        if cached is not None:
            return cached
        account, files = self._read_files(user_id)
        engine = CkksEngine.from_client_artifacts(*self._artifacts(account, files))
        self._engines[user_id] = engine
        return engine

    def public_artifacts(self, user_id: str) -> PublicArtifacts:
        return self.load(user_id).export_public_artifacts()

    def export_zip(self, user_id: str) -> bytes:
        directory = self._user_dir(user_id)
        self._read_files(user_id)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in KEY_FILES:
                archive.write(directory / name, arcname=name)
        return buffer.getvalue()

    def import_zip(self, data: bytes) -> str:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = set(archive.namelist())
                missing = set(KEY_FILES) - names
                if missing:
                    raise KeyManagerError(f"Key bundle is missing {sorted(missing)}")
                files = {name: archive.read(name) for name in KEY_FILES}
        except zipfile.BadZipFile as exc:
            raise KeyManagerError("Key bundle is not a valid zip file") from exc
        try:
            account = json.loads(files.pop(ACCOUNT_FILE).decode("utf-8"))
            user_id = account["user_id"]
            self._user_dir(user_id)
            if int(account["format_version"]) != SERIALIZATION_FORMAT_VERSION:
                raise KeyManagerError("Unsupported key bundle format version")
            # keys are loaded once before writing so a broken bundle never replaces good keys
            public, secret = self._artifacts(account, files)
            engine = CkksEngine.from_client_artifacts(public, secret)
        except KeyManagerError:
            raise
        except Exception as exc:
            raise KeyManagerError(f"Key bundle could not be loaded: {exc}") from exc
        self._write(user_id, public, secret)
        self._engines[user_id] = engine
        return user_id

    def delete(self, user_id: str) -> None:
        self._engines.pop(user_id, None)
        shutil.rmtree(self._user_dir(user_id), ignore_errors=True)
