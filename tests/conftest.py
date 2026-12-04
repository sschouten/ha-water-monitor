import pytest

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def dutch_messages(hass):
    """The tests check the Dutch texts; a new install follows the language of HA."""
    hass.config.language = "nl"
    yield
