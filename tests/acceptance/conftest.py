from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import support  # noqa: E402


@pytest.fixture(scope="session")
def spec():
    return support.load_spec()


@pytest.fixture()
def fake(spec):
    with support.FakeServer(spec, support.REPO) as server:
        yield server


@pytest.fixture()
def env(fake):
    env, root = support.make_env(fake.base_url)
    try:
        yield env
    finally:
        shutil.rmtree(root, ignore_errors=True)
