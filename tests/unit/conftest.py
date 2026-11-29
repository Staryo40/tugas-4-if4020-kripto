from __future__ import annotations

import pytest

from backend.app import create_app
from backend.routes.dependencies import BackendDependencies
from backend.routes.mocks import MockCatalog, MockKeyStore, MockStorage
from shared.crypto import CkksEngine
from shared.profiles import load_profile


@pytest.fixture(scope="session")
def balanced_client_engine() -> CkksEngine:
    return CkksEngine.generate_client(load_profile("balanced"))


@pytest.fixture()
def client_engine(balanced_client_engine: CkksEngine) -> CkksEngine:
    return balanced_client_engine


@pytest.fixture()
def server_engine(client_engine: CkksEngine) -> CkksEngine:
    return CkksEngine.from_public_artifacts(client_engine.export_public_artifacts())


@pytest.fixture()
def mock_dependencies(client_engine: CkksEngine, server_engine: CkksEngine):
    initial_balance = client_engine.encrypt(100_000.0)
    storage_balance = server_engine.deserialize_ciphertext(
        client_engine.serialize_ciphertext(initial_balance)
    )
    return BackendDependencies(
        keystore=MockKeyStore({"user-1": server_engine}),
        catalog=MockCatalog(),
        storage=MockStorage({"user-1": storage_balance}),
    )


@pytest.fixture()
def flask_client(mock_dependencies):
    app = create_app(mock_dependencies, testing=True)
    return app.test_client()
