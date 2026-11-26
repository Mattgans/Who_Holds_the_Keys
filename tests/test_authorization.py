import pytest

from authorization.policy_engine import AuthorizationPolicy


def test_explicitly_allowed_operation():
    policy = AuthorizationPolicy(
        allowed_operations={"light_on"}
    )

    decision = policy.authorize("light_on")

    assert decision.authorized is True


def test_ungranted_operation_is_denied():
    policy = AuthorizationPolicy(
        allowed_operations={"light_on"}
    )

    decision = policy.authorize("light_off")

    assert decision.authorized is False


def test_unknown_operation_is_denied():
    policy = AuthorizationPolicy(
        allowed_operations={"light_on"}
    )

    decision = policy.authorize("unlock_door")

    assert decision.authorized is False


def test_default_policy_denies_everything():
    policy = AuthorizationPolicy()

    decision = policy.authorize("light_on")

    assert decision.authorized is False


def test_invalid_policy_configuration():
    with pytest.raises(ValueError):
        AuthorizationPolicy(
            allowed_operations={"unknown_operation"}
        )