import asyncio

from nlip_sdk.nlip import NLIP_Factory, NLIP_Message

from authorization.gateway import AuthorizationGateway
from authorization.policy_engine import AuthorizationPolicy


def make_request(operation):
    return NLIP_Factory.create_json({"operation": operation})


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
        gateway.handle(make_request("unlock_door"))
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

    response = asyncio.run(gateway.handle(make_request("light_on")))

    assert len(executed) == 1
    assert response.format == "structured"