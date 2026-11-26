"""
Permission definitions for the AI assistant.

The policy uses a default-deny approach.
An operation must be explicitly granted before execution.
"""

SUPPORTED_OPERATIONS = {
    "get_time",
    "get_light",
    "light_on",
    "light_off",
    "show_camera",
}

# Initially, no operations are granted.
# We will explicitly configure these as we build the policy.
DEFAULT_ALLOWED_OPERATIONS = frozenset()