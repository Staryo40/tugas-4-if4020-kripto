"""Server entry point: `python -m backend.main`."""

from __future__ import annotations

import os
from pathlib import Path

from backend.app import create_app
from backend.keystore import FileKeyStore
from backend.routes.dependencies import BackendDependencies
from backend.routes.mocks import MockCatalog
from backend.storage import SqliteStorage


def build_dependencies(data_dir: Path) -> BackendDependencies:
    keystore = FileKeyStore(data_dir / "keys")
    return BackendDependencies(
        keystore=keystore,
        # TODO: replace with the catalog loaded from data/
        catalog=MockCatalog(),
        storage=SqliteStorage(data_dir / "store.db", keystore),
    )


def main() -> None:
    data_dir = Path(os.environ.get("SERVER_DATA_DIR", "server_data"))
    host = os.environ.get("SERVER_HOST", "127.0.0.1")
    port = int(os.environ.get("SERVER_PORT", "5000"))
    app = create_app(build_dependencies(data_dir))
    # Pyfhel objects are shared across requests, so requests are served one at a time
    app.run(host=host, port=port, threaded=False)


if __name__ == "__main__":
    main()
