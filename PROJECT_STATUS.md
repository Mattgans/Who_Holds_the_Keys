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
`examples/camera-app/linux/README.md`. Those libraries were missing from the
local pkg-config checks, and the camera executable has not been built. The pinned
source provides `--camera-test-videosrc` and `--camera-test-audiosrc` for
synthetic media. Resolve which SDK checkout to build, install the documented
dependencies, and build once with `--ninja-jobs 4`. Then verify the camera app's
runtime flags, endpoints, and clusters before implementing any controls.

The door lock and speaker changes remain uncommitted. Live regression checks for devices 1–3 and process-level storage isolation remain open.
