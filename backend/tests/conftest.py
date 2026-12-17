import os

import pytest


def pytest_collection_modifyitems(config, items):
    if os.environ.get("CHORDSCOPE_MODEL_PYTHON"):
        return
    skip = pytest.mark.skip(reason="local model worker is not configured")
    for item in items:
        if "model" in item.keywords:
            item.add_marker(skip)
