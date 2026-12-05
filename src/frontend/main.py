"""Local client service: `python -m frontend.main`. Holds the secret keys and serves the GUI."""

from __future__ import annotations

import io
import os
from pathlib import Path

from flask import Flask, jsonify, request, send_file, send_from_directory

from shared.profiles import PROFILE_DIRECTORY

from .client import (
    ApiClient,
    ApiError,
    ClientInputError,
    ClientService,
    KeyManager,
    KeyManagerError,
    load_id_mapping,
    urllib_transport,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
GUI_DIST = Path(__file__).resolve().parent / "gui" / "dist"


def _error(message: str, status: int):
    return jsonify({"error": {"message": message, "status": status}}), status


def _body() -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ClientInputError("Request body must be a JSON object")
    return payload


def create_client_app(service: ClientService, server_url: str) -> Flask:
    app = Flask(__name__, static_folder=None)

    @app.errorhandler(KeyManagerError)
    @app.errorhandler(ClientInputError)
    def bad_input(exc):
        return _error(str(exc), 400)

    @app.errorhandler(ApiError)
    def server_error(exc: ApiError):
        return _error(f"Server: {exc.message}", exc.status)

    @app.get("/")
    def index():
        if not (GUI_DIST / "index.html").is_file():
            return (
                "GUI is not built. Run: cd src/frontend/gui && npm install && npm run build",
                503,
                {"Content-Type": "text/plain; charset=utf-8"},
            )
        return send_from_directory(GUI_DIST, "index.html")

    @app.get("/assets/<path:filename>")
    def gui_asset(filename: str):
        return send_from_directory(GUI_DIST / "assets", filename)

    @app.get("/local/info")
    def info():
        try:
            prices = service.api.get_catalog()["products"]
        except ApiError:
            prices = {}
        return jsonify(
            {
                "server_url": server_url,
                "accounts": service.keys.list_accounts(),
                "profiles": sorted(path.stem for path in PROFILE_DIRECTORY.glob("*.json")),
                "products": [
                    {"id": product_id, "price": prices.get(product_id)}
                    for product_id in service.mapping["products"]
                ],
                "discount_codes": list(service.mapping["discount_codes"]),
            }
        )

    @app.post("/local/keys")
    def generate_keys():
        body = _body()
        return jsonify(service.generate_keys(body.get("user_id"), body.get("profile_name"))), 201

    @app.get("/local/keys/<user_id>/export")
    def export_keys(user_id: str):
        bundle = service.keys.export_zip(user_id)
        return send_file(
            io.BytesIO(bundle),
            mimetype="application/zip",
            as_attachment=True,
            download_name=f"{user_id}-ckks-keys.zip",
        )

    @app.post("/local/keys/import")
    def import_keys():
        upload = request.files.get("bundle")
        if upload is None:
            raise ClientInputError("Attach the key bundle as the 'bundle' file field")
        user_id = service.keys.import_zip(upload.read())
        return jsonify({"user_id": user_id, "status": "imported"})

    @app.post("/local/activate")
    def activate():
        return jsonify(service.activate(_body().get("user_id"))), 201

    @app.get("/local/balance/<user_id>")
    def balance(user_id: str):
        return jsonify(service.check_balance(user_id))

    @app.post("/local/topup")
    def topup():
        body = _body()
        return jsonify(service.topup(body.get("user_id"), body.get("amount")))

    @app.post("/local/transact")
    def transact():
        body = _body()
        return jsonify(
            service.transact(
                body.get("user_id"),
                body.get("product_id"),
                body.get("discount_code"),
                body.get("quantity"),
            )
        )

    @app.get("/local/history/<user_id>")
    def history(user_id: str):
        return jsonify(service.history(user_id))

    return app


def main() -> None:
    server_url = os.environ.get("SERVER_URL", "http://127.0.0.1:5000")
    keys_dir = Path(os.environ.get("CLIENT_KEYS_DIR", REPO_ROOT / "keys"))
    mapping_path = Path(os.environ.get("ID_MAPPING", REPO_ROOT / "data" / "id_mapping.json"))
    port = int(os.environ.get("CLIENT_PORT", "5001"))
    service = ClientService(
        KeyManager(keys_dir), ApiClient(urllib_transport(server_url)), load_id_mapping(mapping_path)
    )
    # bound to localhost only: this process holds the secret keys
    create_client_app(service, server_url).run(host="127.0.0.1", port=port, threaded=False)


if __name__ == "__main__":
    main()
