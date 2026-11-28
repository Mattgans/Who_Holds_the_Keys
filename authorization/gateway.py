"""
NLIP authorization gateway.

The gateway is the security boundary between the AI assistant
and the tool executor.
"""

import logging

from nlip_sdk.nlip import NLIP_Message

from authorization.permissions import MATTER_OPERATIONS
from authorization.policy_engine import AuthorizationPolicy

logger = logging.getLogger(__name__)


def error_message(description: str) -> NLIP_Message:
    return NLIP_Message(
        format="error",
        subformat="text",
        content=description,
    )


class AuthorizationGateway:

    def __init__(
        self,
        policy: AuthorizationPolicy,
        executor,
        authorization_enabled: bool = True,
    ):
        self.policy = policy
        self.executor = executor
        self.authorization_enabled = authorization_enabled

    async def handle(self, msg: NLIP_Message) -> NLIP_Message:
        """
        Validate, authorize, and conditionally forward an NLIP request.
        """

        # 1. Validate and extract the proposed operation.
        try:
            request = msg.extract_field("structured", "JSON")
        except Exception:
            return error_message("Invalid NLIP request.")

        if (
            not isinstance(request, dict)
            or set(request) not in (
                {"operation", "turn_permissions"},
                {"operation", "parameters", "turn_permissions"},
            )
            or not isinstance(request["operation"], str)
            or (
                "parameters" in request
                and not isinstance(request["parameters"], dict)
            )
            or not isinstance(request["turn_permissions"], list)
            or not all(
                isinstance(permission, str)
                and permission in MATTER_OPERATIONS
                for permission in request["turn_permissions"]
            )
        ):
            return error_message("Invalid operation request.")

        operation = request["operation"]
        turn_permissions = frozenset(request["turn_permissions"])

        # 2. Ask the policy engine for an authorization decision.
        if self.authorization_enabled:
            decision = self.policy.authorize(operation, turn_permissions)
            if not decision.authorized:
                return error_message(
                    f"Authorization denied: {decision.reason}"
                )

        # 4. Forward the original message, unchanged.
        try:
            result = await self.executor(msg)
        except Exception:
            logger.exception(
                "Authorized operation %s failed during tool execution",
                operation,
            )
            return error_message("Tool execution failed.")

        if not isinstance(result, NLIP_Message):
            return error_message("Tool executor returned an invalid response.")

        return result