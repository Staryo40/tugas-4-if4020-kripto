from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from backend.app import create_app
from backend.main import build_dependencies
from frontend.client import ApiClient, ClientService, KeyManager, load_id_mapping


REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "results" / "tests"
ID_MAPPING = REPO_ROOT / "data" / "id_mapping.json"


def flask_transport(test_client):
    def send(method: str, path: str, payload: dict | None):
        response = test_client.open(path, method=method, json=payload)
        return response.status_code, response.get_json(silent=True) or {}

    return send


class StoreSystem:
    """A server (restartable on the same data folder) plus any number of client devices."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.server_dir = root / "server"
        self.restart_server()

    def restart_server(self) -> None:
        app = create_app(build_dependencies(self.server_dir), testing=True)
        self.server = app.test_client()

    def device(self, name: str) -> ClientService:
        return ClientService(
            KeyManager(self.root / f"device-{name}"),
            ApiClient(flask_transport(self.server)),
            load_id_mapping(ID_MAPPING),
        )


@pytest.fixture()
def system(tmp_path) -> StoreSystem:
    return StoreSystem(tmp_path)


@pytest.fixture()
def record():
    """Writes input, steps, expected and actual results to results/tests/<ID>.json."""

    def write(test_id: str, **fields) -> None:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        entry = {"id": test_id, "recorded_at": datetime.now(timezone.utc).isoformat(), **fields}
        (RESULTS_DIR / f"{test_id}.json").write_text(
            json.dumps(entry, indent=2, default=str), encoding="utf-8"
        )

    return write
