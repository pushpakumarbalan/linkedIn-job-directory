import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str):
    return json.loads((FIXTURES / f"{name}.json").read_text())


@pytest.fixture
def load_fixture():
    return fixture


@pytest.fixture
def patch_http(monkeypatch):
    """Make an adapter module's fetch_json return a fixture instead of calling the network."""
    def _patch(module, payload_or_fn):
        fn = payload_or_fn if callable(payload_or_fn) else (lambda *a, **k: payload_or_fn)
        monkeypatch.setattr(module, "fetch_json", fn)
    return _patch
