import os
import tempfile

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "helpdesk-tests.db")
)
# Deterministic test-only key; production keys come from a secret manager.
os.environ.setdefault(
    "FIELD_ENCRYPTION_KEY",
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
)
# Tests exercise the local identity shim; deployment configs never set this.
os.environ.setdefault("DEMO_MODE", "true")

from apps.api.app.db import engine, init_db  # noqa: E402
from apps.api.app.main import app  # noqa: E402
from apps.api.app.models import Base  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    """Each test starts from the same seeded mock scope."""
    Base.metadata.drop_all(engine)
    init_db()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
