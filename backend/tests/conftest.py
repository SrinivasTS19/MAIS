import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))   # make backend/ importable

from app import create_app          # noqa: E402
from tests.fake_repo import FakeRepo  # noqa: E402


@pytest.fixture
def client():
    app = create_app(repo=FakeRepo(), config={"TESTING": True, "SECRET_KEY": "test-secret"})
    return app.test_client()
