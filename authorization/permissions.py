"""
Permission definitions for the AI assistant.

The policy uses a default-deny approach.
An operation must be explicitly granted before execution.
"""

MATTER_OPERATION_DEVICE = {
    "get_light": "light",
    "light_on": "light",
    "light_off": "light",
    "light.set_color": "light",
    "light.set_brightness": "light",
    "plug.read": "plug",
    "plug.on": "plug",
    "plug.off": "plug",
    "thermostat.read": "thermostat",
    "thermostat.set_heating": "thermostat",
    "thermostat.set_cooling": "thermostat",
    "thermostat.set_mode": "thermostat",
    "door.read": "door_lock",
    "door.lock": "door_lock",
    "door.unlock": "door_lock",
    "speaker.read": "speaker",
    "speaker.on": "speaker",
    "speaker.off": "speaker",
    "speaker.set_volume": "speaker",
    "speaker.play_chime": "speaker",
    "camera.read": "camera",
    "camera.live_feed": "camera",
    "window.read": "window_contact_sensor",
}

MATTER_OPERATIONS = frozenset(MATTER_OPERATION_DEVICE)

SUPPORTED_OPERATIONS = frozenset({
    "get_time",
    "show_camera",
}) | MATTER_OPERATIONS

# Default-deny: the Matter gateway grants operations only through explicit policy configuration.
DEFAULT_ALLOWED_OPERATIONS = frozenset()