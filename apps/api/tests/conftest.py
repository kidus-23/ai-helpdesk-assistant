from types import SimpleNamespace

import pytest


@pytest.fixture
def request_stub():
    return SimpleNamespace(headers={}, state=SimpleNamespace(correlation_id="test"))
