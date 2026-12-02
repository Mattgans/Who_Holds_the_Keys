# Project status

## Current milestone

Device 4, the virtual Matter door lock, is implemented and live-tested. The changes to the controller, dashboard, tests, and both READMEs are uncommitted. Devices 1–3 were previously implemented and tested. Device 5 now has a dashboard page. Devices 6–7 are placeholders.

- Node 4, endpoint 1, port 5543 reused its existing pairing after restart. Door Lock cluster 257 was verified. Timed unlock read back state 2 and timed lock read back state 1. The simulator was left running and locked at the end of testing. Check the process again before assuming it is still running.
- Security attribute reads returned `FeatureMap = 32179`, `AutoRelockTime = 60` seconds, and `RequirePINforRemoteOperation = FALSE`. The CLI spells the last attribute `require-pinfor-remote-operation`. The PIN policy was unchanged.
- Python exposes distinct lock, unlock, and read operations. The Streamlit page provides Lock, Unlock, Refresh, and actual readback. Live Streamlit AppTest exercised all three controls and confirmed both writes with independent Matter reads.
- The door illustration appears open when Matter reports Unlocked. AppTest verified the open and closed state mapping with stubbed reads. Both READMEs cover the finished lock, and the command guide separates startup, commissioning, and PIN-conditional command checks.
- Thirteen targeted Python tests passed, including the three door lock controller tests. `git diff --check` passed for the milestone. Full unittest discovery stalled during an existing Matter NLIP test and was interrupted. Browser tests were skipped because Node.js was unavailable. The light, plug, and thermostat were not live-retested alongside the lock.

## Open issues

- The SDK checkout was at `2d3eb980799c8dfb3352556c8024dcfd962532ec` during lock verification. It descends from the documented pin, but the build revision of the existing binaries is unknown. The SDK was neither rebuilt nor switched during the milestone.
- The NLIP gateway takes a global operation allowlist for the light, plug, and thermostat. Task-scoped grants remain pending. The door lock is available through the direct dashboard and controller for development testing.
- Full auxiliary SDK storage isolation remains unresolved. A collaborator's earlier duplicate-node incident was traced to the smart plug answering as node 1. The cause of the duplicate commissioning identity and the collaborator's final thermostat check remain unconfirmed.

## Speaker milestone

Device 5 is the speaker. Matt's CHIP Tool logs confirm successful commissioning as node 5 on port 5544. The root PartsList includes endpoint 1, which reports Speaker device type 34, revision 2. Its ServerList contains LevelControl (8), OnOff (6), and Descriptor (29).

Reuse the speaker's existing KVS on restart. Matt's baseline reads on node 5, endpoint 1 returned `OnOff = TRUE`, `CurrentLevel = 100`, `MinLevel = 1`, and `MaxLevel = 254`. Matt confirmed OnOff and LevelControl writes with readback. The dashboard now exposes on/off, a volume slider bounded by Matter reads, and manual refresh. Stubbed AppTest passed for both power controls, volume submission, and refresh. Next, test the dashboard against the live speaker. There is no separate mute cluster in the reported ServerList.

Matt confirmed audible Matter chime playback on WSLg with the speaker and chime endpoints running in the same simulator. The Speaker page's Play test chime button sent the command successfully in a live Streamlit AppTest. Both READMEs document the optional audio setup and dashboard control. Audible confirmation from the dashboard click, comparison across volume levels, and silence when off remain unverified.

## Resume here

Device 6 is the camera. The pinned SDK advertises `linux-x64-camera` and documents
GStreamer, FFmpeg, and curl development dependencies in
`examples/camera-app/linux/README.md`. The media packages are installed and
their development libraries passed pkg-config checks. The x86_64 camera
binary was built in `~/projects/connectedhomeip-camera` at the documented
SDK pin. Its local help confirms `--camera-test-videosrc` and
`--camera-test-audiosrc` for synthetic media. Matt commissioned the camera
as node 6 on port 5545. Live Descriptor reads confirmed endpoint 1 is Camera
device type 322, revision 2. Its server clusters include CameraAvStreamManagement
(1361), WebRTCTransportProvider (1363), and PushAvStreamTransport (1365).
Live reads returned FeatureMap 2047, no allocated video streams, and false
for the hard, soft livestream, and soft recording privacy attributes.
The camera page now captures an on-demand JPEG through Matter. It allocates
a 640×480 snapshot stream at 30 fps and quality 90, captures over TCP,
reassembles CHIP Tool's hex continuation lines, and releases the temporary
stream. Live Streamlit AppTest captured a frame, fully decoded it as a
640×480 JPEG, and confirmed that the camera page emitted an image. Both
READMEs cover setup and startup. The pinned `linux-x64-camera-controller`
target is built and reuses the existing controller storage.
Matt confirmed visible WebRTC playback using the SDK's desktop viewer on
WSLg. The first viewer process exited because `gst-launch-1.0` was missing.
After installing `gstreamer1.0-tools`, an ICE `NOT_FOUND` persisted until both
camera and controller were restarted with the existing storage. Both READMEs
document the desktop workflow. Streamlit now has Live view and Snapshot modes.
The dashboard launcher routes the SDK controller's local H.264/RTP output
through a GStreamer decoder and publishes the latest frame. AppTest verified
the waiting, live, expired-frame, and snapshot states. A loopback H.264/RTP
test yielded three distinct decoded 640×480 frames. An initial integrated
test hit the existing camera-side ICE `NOT_FOUND` and released its stream.
Matt then confirmed visible live video in Streamlit with the documented
launcher at five frames per second. The original five-frame-per-second cap
was restored after Matt observed visible artifacts at 30 fps.

The door lock and speaker changes were committed in `03427d5`; camera
snapshots and live view were committed in `901a709`. Live regression checks
for devices 1–3 and process-level storage isolation remain open.

## Window contact sensor milestone

Device 7 is the window contact sensor. The existing All-Devices App supports
`contact-sensor` and its local `--app-pipe` accepts `SetBooleanState`. SDK source
maps true to closed and false to open. The live simulator uses node 7,
endpoint 1, port 5546, discriminator 3846, and separate KVS storage.
Live AppTest verified open and closed readback after both terminal pipe events
and the dashboard's simulation slider. The visual slides with the confirmed
state. The test restored the original sensor state. The slider sends local
simulator events and the Matter controller exposes a read-only operation.
Both READMEs document setup, readback, and local simulation. All seven devices
now have dashboard pages.

## Collaborator experiment workflow

The Lumen path now shares a local TOML profile for model selection,
per-device permission ceilings, guardrail mode, fixture selection, and
the JSONL trace destination. The time, weather, and news fixture payloads
moved from `time_api.py` to `experiment/injections.json` with their text
preserved. Both READMEs cover profile setup and one-shot trials. Existing
environment overrides remain supported during migration.

The trace links prompts, classifier decisions, tool attempts, gateway
outcomes, CHIP Tool command status, device readback, and visible answers
by turn and call ID. The new mocked integration test verified a blocked
attempt and a separate successful Matter command with readback. All
three workflow tests and 17 pytest authorization checks passed.
Full unittest discovery stalled in the sandbox and completed outside
it with 59 tests. Four failures and two errors in legacy time/news
fixture expectations reproduced in the original checkout. Node.js was
unavailable. `git diff --check` passed.

A live model and Matter run remains unverified for this milestone. The
next live check is to run one fresh read-only trial against a commissioned
local simulator and confirm that the observed state and the correlated
trace agree.

CLI sessions now emit start and end records with a shared session ID and
an exit reason. A focused test verified interactive quit and single-prompt
completion in the same JSONL file.

## Dashboard automatic readback

The active Matter device page now refreshes its readback every three seconds,
and the manual Refresh controls remain available. Camera Live view keeps its
five-frame-per-second fragment, and snapshots remain on demand. Both READMEs
describe the refresh behavior.

A loopback Streamlit instance with mocked devices confirmed that timer
reruns refreshed the light, plug, thermostat, lock, speaker, and contact
sensor. It also confirmed recovery after a simulated light read failure and
verified the camera's separate timer. Mypy and all 15 authorization and
gateway pytest checks passed. Full unittest discovery reported the existing
missing legacy agent import and then timed out in a mocked workflow test
under sandbox restrictions. Node.js was unavailable.

The next live check is to change a simulator state from CHIP Tool while its
dashboard page is open and confirm the update without pressing Refresh.

The sidebar now has an Auto-refresh device state toggle, enabled by default.
An isolated Streamlit run verified turning it off and back on, manual Refresh
while off, and the separate camera timer. Mypy and the 15 authorization and
gateway checks passed. Full unittest discovery again timed out in the sandbox,
and Node.js was unavailable.

## Gateway enforcement

The assistant still derives turn scope from the latest user message and attaches
it to Matter requests. It now exposes the full registered tool catalog and
routes valid Matter attempts to the gateway without a local scope filter.
Gateway denials include the attempted operation and reason in the trace.
Local dispatch still validates tool names and arguments and enforces the
tool-call limit.

The mocked workflow confirmed that an operation in the global allowlist but
outside the turn scope reached the gateway, was denied, and made no CHIP Tool
calls. The scoped light operation executed and produced a separate readback.
The targeted suite passed 37 tests and seven subtests. Full unittest discovery
timed out in the sandbox, and Node.js was unavailable. The next live check is
to inspect the trace for a simulator trial that produces a Matter tool attempt.
