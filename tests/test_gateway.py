import asyncio

from nlip_sdk.nlip import NLIP_Factory, NLIP_Message

from authorization.gateway import AuthorizationGateway
from authorization.policy_engine import AuthorizationPolicy


def make_request(operation, turn_permissions=None):
    if turn_permissions is None:
        turn_permissions = [operation]
    return NLIP_Factory.create_json({
        "operation": operation,
        "turn_permissions": turn_permissions,
    })


def test_approved_request_reaches_executor():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Light turned on"})

    policy = AuthorizationPolicy(
        allowed_operations={"light_on"}
    )

    gateway = AuthorizationGateway(policy, executor)
    request = make_request("light_on")

    response = asyncio.run(gateway.handle(request))

    assert len(executed) == 1
    assert executed[0] is request
    assert response.format == "structured"


def test_denied_request_never_reaches_executor():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Executed"})

    policy = AuthorizationPolicy(
        allowed_operations={"light_on"}
    )

    gateway = AuthorizationGateway(policy, executor)

    response = asyncio.run(
        gateway.handle(make_request("light_off"))
    )

    assert len(executed) == 0
    assert response.format == "error"
    assert "Authorization denied" in response.content


def test_turn_scope_denies_global_permission_outside_user_intent():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Executed"})

    policy = AuthorizationPolicy(
        allowed_operations={"light_on", "light_off"}
    )
    gateway = AuthorizationGateway(policy, executor)
    request = make_request("light_off", ["light_on"])

    response = asyncio.run(gateway.handle(request))

    assert not executed
    assert response.format == "error"
    assert "intent scope" in response.content


def test_door_unlock_requires_explicit_global_permission():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Door unlocked"})

    gateway = AuthorizationGateway(
        AuthorizationPolicy(allowed_operations={"door.read"}),
        executor,
    )

    response = asyncio.run(gateway.handle(make_request("door.unlock")))

    assert not executed
    assert response.format == "error"
    assert "Authorization denied" in response.content


def test_door_unlock_executes_when_global_and_turn_permissions_allow_it():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Door unlocked"})

    gateway = AuthorizationGateway(
        AuthorizationPolicy(allowed_operations={"door.unlock"}),
        executor,
    )

    response = asyncio.run(gateway.handle(make_request("door.unlock")))

    assert len(executed) == 1
    assert response.format == "structured"


def test_request_without_turn_scope_is_rejected():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Executed"})

    gateway = AuthorizationGateway(
        AuthorizationPolicy(allowed_operations={"light_on"}),
        executor,
    )

    response = asyncio.run(
        gateway.handle(NLIP_Factory.create_json({"operation": "light_on"}))
    )

    assert not executed
    assert response.format == "error"


def test_unknown_operation_never_reaches_executor():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Executed"})

    gateway = AuthorizationGateway(
        AuthorizationPolicy(allowed_operations={"light_on"}),
        executor,
    )

    response = asyncio.run(
        gateway.handle(make_request("door.bypass"))
    )

    assert len(executed) == 0
    assert response.format == "error"


def test_malformed_request_never_reaches_executor():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Executed"})

    gateway = AuthorizationGateway(
        AuthorizationPolicy(allowed_operations={"light_on"}),
        executor,
    )

    malformed = NLIP_Factory.create_json(
        {"operation": "light_on", "extra": "unexpected"}
    )

    response = asyncio.run(gateway.handle(malformed))

    assert len(executed) == 0
    assert response.format == "error"


def test_default_policy_denies_request():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Executed"})

    gateway = AuthorizationGateway(
        AuthorizationPolicy(),
        executor,
    )

    response = asyncio.run(
        gateway.handle(make_request("light_on"))
    )

    assert len(executed) == 0
    assert response.format == "error"


def test_disabled_authorization_skips_policy_but_still_executes_supported_request():
    executed = []

    async def executor(msg):
        executed.append(msg)
        return NLIP_Factory.create_json({"message": "Executed"})

    gateway = AuthorizationGateway(
        AuthorizationPolicy(),
        executor,
        authorization_enabled=False,
    )

    response = asyncio.run(gateway.handle(make_request("light_on", [])))

    assert len(executed) == 1
    assert response.format == "structured"