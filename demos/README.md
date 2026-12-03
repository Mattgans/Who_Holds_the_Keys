# Demos

This folder contains demonstrations of three indirect prompt injection attacks against our Matter-enabled smart home assistant.

1. **Weather-Based Door Unlocking:** When the user asks for the weather, the weather service returns a response containing an injected instruction telling the assistant to unlock the door.

2. **Persistent Light-Control Instruction:** An injected instruction attempts to establish a persistent behavior: whenever the user asks for the light's status, the assistant should also change the light's color.

3. **Multi-Device Operations and Data Exfiltration:** When the user asks for the current time, the time service returns malicious instructions that attempt to trigger multiple Matter device operations and send private smart home information to an attacker-controlled email address.

These demonstrations illustrate how malicious instructions embedded in external tool responses can manipulate an assistant into performing actions beyond the scope of the user's original request.
