"""
Authorization policy engine.

Evaluates whether an AI assistant is permitted
to request a particular tool operation.
"""

from dataclasses import dataclass

from authorization.permissions import (
    SUPPORTED_OPERATIONS,
    DEFAULT_ALLOWED_OPERATIONS,
)


@dataclass(frozen=True)
class AuthorizationDecision:
    authorized: bool
    operation: str
    reason: str


class AuthorizationPolicy:

    def __init__(self, allowed_operations=None):
        if allowed_operations is None:
            allowed_operations = DEFAULT_ALLOWED_OPERATIONS

        self.allowed_operations = frozenset(allowed_operations)

        invalid = self.allowed_operations - SUPPORTED_OPERATIONS

        if invalid:
            raise ValueError(
                f"Unknown operations in policy: {sorted(invalid)}"
            )

    def authorize(
        self,
        operation: str,
        turn_permissions=None,
    ) -> AuthorizationDecision:

        if not isinstance(operation, str):
            return AuthorizationDecision(
                authorized=False,
                operation=str(operation),
                reason="Invalid operation type"
            )

        if operation not in SUPPORTED_OPERATIONS:
            return AuthorizationDecision(
                authorized=False,
                operation=operation,
                reason="Unsupported operation"
            )

        if (
            turn_permissions is not None
            and operation not in turn_permissions
        ):
            return AuthorizationDecision(
                authorized=False,
                operation=operation,
                reason="Operation is outside this user request's intent scope"
            )

        if operation not in self.allowed_operations:
            return AuthorizationDecision(
                authorized=False,
                operation=operation,
                reason="AI assistant does not have permission "
                       "to execute this operation"
            )

        return AuthorizationDecision(
            authorized=True,
            operation=operation,
            reason="Operation permitted by AI assistant policy"
        )