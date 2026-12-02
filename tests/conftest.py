import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    for item in items:
        if not any(item.get_closest_marker(kind) for kind in ("unit", "integration", "e2e")):
            item.add_marker(pytest.mark.unit)
