"""Activate, CheckBalance and GetTransact."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from shared.crypto import CkksEngine, PublicArtifacts
from shared.schemas import IDENTIFIER_PATTERN, ActivateRequest, RequestValidationError

from .dependencies import AccountExistsError, AccountNotFoundError, BackendDependencies


def _error(message: str, status: int):
    return jsonify({"error": {"message": message, "status": status}}), status


def _json_object():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise RequestValidationError("Request body must be a JSON object")
    return payload


def _user_id(raw: str) -> str:
    if not IDENTIFIER_PATTERN.fullmatch(raw):
        raise RequestValidationError("user_id is not a valid identifier")
    return raw


def create_account_blueprint(dependencies: BackendDependencies) -> Blueprint:
    blueprint = Blueprint("account", __name__, url_prefix="/api")

    @blueprint.post("/activate")
    def activate():
        try:
            parsed = ActivateRequest.parse(_json_object())
            artifacts = PublicArtifacts(
                profile_name=parsed.profile_name,
                format_version=parsed.format_version,
                context_b64=parsed.context_b64,
                public_key_b64=parsed.public_key_b64,
                relin_key_b64=parsed.relin_key_b64,
            )
            # everything is loaded and checked before anything is written
            engine = CkksEngine.from_public_artifacts(artifacts)
            initial_balance = engine.deserialize_ciphertext(parsed.initial_balance_ct_b64)
            engine = dependencies.keystore.save(parsed.user_id, artifacts)
            try:
                dependencies.storage.create_account(parsed.user_id, initial_balance)
            except Exception:
                dependencies.keystore.delete(parsed.user_id)
                raise
            return (
                jsonify(
                    {
                        "user_id": parsed.user_id,
                        "status": "activated",
                        "balance_ct_b64": engine.serialize_ciphertext(initial_balance),
                    }
                ),
                201,
            )
        except RequestValidationError as exc:
            return _error(str(exc), 400)
        except AccountExistsError:
            return _error("Account is already activated", 409)
        except FileNotFoundError:
            return _error("Unknown CKKS profile", 400)
        except (TypeError, ValueError, RuntimeError) as exc:
            return _error(f"Invalid public artifacts or ciphertext: {exc}", 400)

    @blueprint.get("/catalog")
    def catalog():
        # prices are public, the server already uses them as plaintext
        return jsonify({"products": dependencies.catalog.prices()})

    @blueprint.get("/balance/<user_id>")
    def check_balance(user_id: str):
        try:
            user_id = _user_id(user_id)
            engine = dependencies.keystore.load_engine(user_id)
            balance = dependencies.storage.load_balance(user_id)
            return jsonify(
                {"user_id": user_id, "balance_ct_b64": engine.serialize_ciphertext(balance)}
            )
        except RequestValidationError as exc:
            return _error(str(exc), 400)
        except AccountNotFoundError:
            return _error("Account is not activated", 404)

    @blueprint.get("/transactions/<user_id>")
    def get_transactions(user_id: str):
        try:
            user_id = _user_id(user_id)
            engine = dependencies.keystore.load_engine(user_id)
            records = dependencies.storage.list_transactions(user_id)
            return jsonify(
                {
                    "user_id": user_id,
                    "transactions": [
                        {
                            "transaction_id": record.transaction_id,
                            "metadata_ct_b64": engine.serialize_ciphertext(record.metadata),
                            "bill_ct_b64": engine.serialize_ciphertext(record.bill),
                        }
                        for record in records
                    ],
                }
            )
        except RequestValidationError as exc:
            return _error(str(exc), 400)
        except AccountNotFoundError:
            return _error("Account is not activated", 404)

    return blueprint
