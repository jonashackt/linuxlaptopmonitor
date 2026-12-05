import pytest
from helpers import ROOT

from pipeline.config import load_config


@pytest.fixture
def config():
    return load_config(ROOT / "config")
