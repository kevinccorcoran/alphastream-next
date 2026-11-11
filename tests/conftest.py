"""Tests never touch the real data folder, the live warehouse or this machine's .env.

Importing the dashboard draws its page once, which reads the copy in the data folder. So before any test
module is imported, the data folder points at an empty temporary one. Tests that need data set their own."""

import os
import tempfile

import pytest

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="engine-tests-")
os.environ.pop("LIVE_DIR", None)

from engine import config  # noqa: E402  (after DATA_DIR is set)


@pytest.fixture(autouse=True)
def no_env_file(monkeypatch):
    """Settings come only from what a test sets, never from this machine's .env."""
    monkeypatch.setattr(config, "_env_file", lambda: {})
