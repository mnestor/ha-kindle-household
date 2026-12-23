import pytest


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    """Let Home Assistant load the integration from this repository."""
