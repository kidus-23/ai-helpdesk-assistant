import os
import tempfile

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "helpdesk-tests.db")
)

from apps.api.app.main import app  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
