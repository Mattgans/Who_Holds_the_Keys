# Who Holds the Keys?

## Scope and session workflow

- This CS 598 project studies indirect prompt injection, excessive agent permissions, and task-scoped authorization using locally controlled virtual Matter devices. Keep the Matter path backed by actual protocol communication and device readback. The legacy REST/NLIP prototype has separate state.
- Inspect Git status, relevant history, source, tests, and [PROJECT_STATUS.md](PROJECT_STATUS.md) before changing anything. Preserve existing work and verify implementation claims against the checkout. Work on one device at a time and verify its capabilities before adding controls.
- Matt maintains the Matter simulators, Python controller, Streamlit dashboard, and reproducibility docs. Julia maintains authorization. Inspect `authorization/` and coordinate changes to its code and tests before editing them.

## Architecture and security

- The direct test interface is Streamlit → `matter/controller.py` → CHIP Tool → Matter → virtual devices. Keep it distinct from the research agent path, which routes LLM operations via NLIP and an authorization gateway before calling the controller. Keep the dashboard independently runnable without Ollama, Lumen, NLIP, or the legacy REST API.
- Enforce authorization outside the model. Derive task grants from trusted user intent. Treat external tool responses as untrusted data, and prevent the model from adding its own grants. Keep permissions granular by device and operation, including separate read/write and lock/unlock grants. Consult the existing permission registry before choosing identifiers.
- Keep controller operations explicit and device-specific. Validate inputs, use subprocess argument lists with `shell=False`, and surface failures. Never expose arbitrary CHIP Tool arguments through agent tools. Keep attempted calls, authorization decisions, actual execution, and device readback distinguishable in experiments.
- Preserve the legacy time-tool prompt injection experiment and tests. Run device operations and experiments only against authorized local research simulators. Preserve existing device security settings, including required remote PIN authentication.

## Environment and simulator addresses

- Use Python 3.12 and `uv` from the research repository. Run SDK builds and CHIP Tool commands from the separate `~/projects/connectedhomeip` checkout. The primary environment is x86_64 Ubuntu 24.04 under WSL2. Keep paths portable across collaborators' Ubuntu environments and use the configured `CHIP_TOOL_PATH` and `CHIP_STORAGE_DIR`.
- The documented SDK pin is `67f4370894e9a4e0066da4709c85cf0c695200ba`. Verify the checkout and record discrepancies. Discuss any revision change first. Reuse existing binaries where possible, and use `--ninja-jobs 4` when a build is needed. SDK target listings can use grouped notation. Leave the SDK's Python project configuration alone.

| Device | Node | Endpoint | Operational port | Discriminator |
|---|---:|---|---:|---:|
| Color-changing light | 1 | 1 | 5540 | 3840 |
| Smart plug | 2 | 1 | 5541 | 3841 |
| Thermostat | 3 | 1 | 5542 | 3842 |
| Door lock | 4 | 1 | 5543 | 3843 |
| Speaker | 5 | 1 proposed | 5544 reserved | 3844 reserved |
| Camera | 6 | 1 proposed | 5545 reserved | 3845 reserved |
| Window contact sensor | 7 | 1 proposed | 5546 reserved | 3846 reserved |

- Verify endpoint and cluster support before implementing a planned device. Port, discriminator, and commissioned node identity are independent. For discovery or unsupported-cluster errors, check which port actually answered for the expected node.
- Prefer one terminal per simulator and bind the dashboard to loopback. Reuse the controller and each device's separate KVS under `~/matter-storage/`. Try operational reads after restart. Commission only on initial setup or after an intentional reset. Back up only the affected device's storage if a reset is authorized. Preserve shared auxiliary SDK files under `/tmp`, and verify process-level storage isolation before formal experiments.
- Keep local `.env`, credentials, private Matter storage, binaries, SDK build output, and virtual environments out of Git and tool output. Refer to `.env.example` for configuration names.

## Implementation, verification, and handoff

- Preserve existing device methods and dashboard routing. Keep live Matter readback as the source of truth. Use `st.html()` for device visuals and escape untrusted HTML content. Display partial and unknown lock states explicitly. Keep any simulator-side state controls separate from the agent API for read-only sensors.
- Verify a device through CHIP Tool before adding Python and dashboard controls. Check node, endpoint, port, clusters, supported attributes, command status, and actual state after each write. Test invalid input, error reporting, and independence from the other devices. Add focused mocked subprocess tests for controller behavior that live tests cannot reliably cover.
- Run `uv run python -B -m unittest discover -s tests -v`. Also check the relevant pytest-style authorization tests and, when Node.js is available, run `node --test tests/test_light_page.cjs tests/test_cam_page.cjs`. Record which checks ran, failed, stalled, or remain unverified.
- After each device milestone, update [readme.md](readme.md) and the command-focused [readme_commands_only.md](readme_commands_only.md). Keep setup, one-time builds, commissioning, restart commands, and optional legacy commands easy to distinguish. Preserve unrelated sections.
- Update [PROJECT_STATUS.md](PROJECT_STATUS.md) after each significant milestone with what changed, what was verified, outstanding blockers, and the next concrete step. Keep temporary progress there.
- Review `git status`, `git diff`, and `git diff --check` before a milestone commit. Stage only relevant files and commit after approval. Get explicit approval before pushing, discarding local changes, rewriting history, or resetting credentials. Discuss expensive rebuilds or launching multiple long-running services first.
