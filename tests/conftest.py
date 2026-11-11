"""Tests never touch the real data folder or the live warehouse.

Importing the dashboard draws its page once, which reads the copy in the data folder. So before any test
module is imported, the data folder points at an empty temporary one. Tests that need data set their own."""

import os
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="engine-tests-")
os.environ.pop("LIVE_DIR", None)
