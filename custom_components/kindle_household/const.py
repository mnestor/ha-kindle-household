"""Constants for Kindle household."""

from datetime import timedelta

DOMAIN = "kindle_household"
CONF_KEY = "key"
DEFAULT_PORT = 8098
REPOSITORY = "https://github.com/mnestor/ha-kindle-household"

SCAN_INTERVAL = timedelta(minutes=5)
# While the app is asking Amazon, so the new numbers show up soon after.
BUSY_INTERVAL = timedelta(seconds=20)
