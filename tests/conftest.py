from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from finance_analyst.api.app import create_app
from finance_analyst.config import Settings
from finance_analyst.factory import build_service

SAMPLES = Path(__file__).resolve().parent.parent / "data" / "samples"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 't.db'}", demo_mode=True)


@pytest.fixture
def svc(settings):
    return build_service(settings)


@pytest.fixture
def loaded(svc):
    for f in sorted(SAMPLES.iterdir()):
        svc.ingest(f.name, f.read_bytes())
    return svc


@pytest.fixture
def client(settings, svc):
    with TestClient(create_app(settings, svc)) as c:
        yield c


@pytest.fixture
def loaded_client(settings, loaded):
    with TestClient(create_app(settings, loaded)) as c:
        yield c
