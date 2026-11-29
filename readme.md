# Who Holds the Keys?

Synthetic smart-home security research testbed using Python, NLIP, and virtual Matter devices.

## Development environment

| Component | Windows | macOS |
| --- | --- | --- |
| Linux environment | WSL2, Ubuntu 24.04 LTS | Ubuntu 24.04 LTS VM |
| Architecture | x86_64 (tested) | ARM64 on Apple Silicon; x86_64 on Intel |
| Python | 3.12 | 3.12 |
| Package manager | uv | uv |
| Matter SDK | connectedhomeip | connectedhomeip |
| SDK commit | `67f4370894e9a4e0066da4709c85cf0c695200ba` | Same commit |

The Matter color-changing light, smart plug, thermostat, door lock, speaker,
camera, window contact sensor, and Streamlit dashboard have been tested on
Windows/WSL2. The macOS VM instructions are a proposed equivalent setup, not
yet tested on the partner's machine.

There are currently two separate prototypes: the original REST/NLIP light and the real-Matter multi-device testbed with a Streamlit dashboard. They do not yet share device state or authorization middleware.

For a command-only setup and restart guide, see [README_COMMANDS.md](README_COMMANDS.md).

## 1. Windows setup (WSL2)

In Windows PowerShell (administrator if required):

```powershell
wsl --install -d Ubuntu-24.04
```

Restart if prompted, open Ubuntu, and create your Linux user. Verify from PowerShell with `wsl -l -v` that the distribution uses version 2. Install [VS Code](https://code.visualstudio.com/) on Windows and the Microsoft WSL extension. Run all remaining Linux commands in the Ubuntu terminal, not PowerShell. Keep source files under `~/projects`, not `/mnt/c`.

## 2. macOS setup (Ubuntu VM)

1. Check Apple menu > About This Mac to determine whether the Mac has Apple Silicon (M-series) or Intel.

2. Install [UTM](https://getutm.app/) or use an existing Ubuntu VM.

3. Download Ubuntu 24.04 LTS from [Ubuntu](https://ubuntu.com/download/server): ARM64 for Apple Silicon, AMD64 for Intel. Use a matching architecture and virtualization rather than x86 emulation on Apple Silicon.

4. Create the Linux VM, using shared/NAT networking. Suggested resources: 4 CPU cores, 8 GiB RAM if the host can spare it, and 60–100 GB disk. Reduce parallel builds on low-memory machines.

5. Install Ubuntu and log in. Use the VM terminal or VS Code Remote - SSH to the VM. For SSH, install `openssh-server` in Ubuntu, run `sudo systemctl enable --now ssh`, and use the VM address shown by `hostname -I` if reachable from the Mac. Install the Remote - SSH extension on macOS. Use your Linux username and the VM IP in the SSH connection. Do not expose SSH or lab services publicly.

6. Run the following shared steps inside Ubuntu, not the macOS terminal (unless explicitly noted).

## 3. Shared Ubuntu setup (both platforms)

```bash
lsb_release -a
uname -m
python3 --version
sudo apt update
sudo apt install -y git openssh-client lsb-release curl wget build-essential python3 python3-pip python3-venv cmake ninja-build pkg-config unzip zip ca-certificates
mkdir -p ~/projects
cd ~/projects
```

Set up GitHub SSH if needed:

```bash
ssh-keygen -t ed25519 -C "your_github_email@example.com"
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

Add only the public key to [GitHub SSH keys](https://github.com/settings/keys). Verify the host fingerprint against [GitHub's published fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) before accepting it. Then:

```bash
ssh -T git@github.com
git clone git@github.com:Mattgans/Who_Hold_the_Keys.git
cd Who_Hold_the_Keys
```

You need repository access. On Windows/WSL, run `code .` to open it; on Mac, open the folder in the VM or remote VS Code window. Install Python, Pylance and C/C++ extensions in the remote environment as needed.

Install uv and synchronize dependencies:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv --version
uv sync
uv run python --version
```

Select `.venv/bin/python` in VS Code. Package management: `uv add package-name`, `uv sync`, `uv run script.py`.

`uv sync` installs the Python dependencies tracked in `pyproject.toml` and
`uv.lock`. Install Ubuntu build and media dependencies with `apt`. See the
[camera media packages](readme_commands_only.md#camera-media-dependencies-device-6-only)
and [optional WSLg speaker audio packages](readme_commands_only.md#optional-speaker-sound-test-on-wslg).

Create a local configuration file if one does not already exist:

```bash
[ -f .env ] || cp .env.example .env
chmod 600 .env
git check-ignore .env
```

## 4. Matter SDK installation (both platforms)

```bash
sudo apt install -y git gcc g++ pkg-config cmake curl libssl-dev libdbus-1-dev libglib2.0-dev libavahi-client-dev ninja-build python3-venv python3-dev python3-pip unzip libgirepository1.0-dev libcairo2-dev libreadline-dev libevent-dev default-jre
cd ~/projects
git clone --no-checkout https://github.com/project-chip/connectedhomeip.git
cd connectedhomeip
git checkout 67f4370894e9a4e0066da4709c85cf0c695200ba
python3 scripts/checkout_submodules.py --shallow --platform linux
source scripts/activate.sh
git rev-parse HEAD
gn --version
ninja --version
```

If already cloned, fetch the pinned commit if necessary and check it out rather than cloning again. Optional: `pw cli-analytics --opt-out`. Reactivate with `source scripts/activate.sh` in new build terminals. Check available storage and memory with `df -h ~` and `free -h`.

### Windows / Intel Mac (x86_64 Ubuntu)

```bash
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-light-no-ble build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-chip-tool build
```

### Apple Silicon Mac (ARM64 Ubuntu)

First check the available targets in the pinned checkout:

```bash
uname -m
./scripts/build/build_examples.py targets | grep linux-arm64
```

If both corresponding targets are listed, try:

```bash
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-arm64-light-no-ble build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-arm64-chip-tool build
```

ARM64 target support and native build dependencies must be confirmed on the VM; some targets require additional toolchains. If unavailable, consult the [Matter build guide](https://project-chip.github.io/connectedhomeip-doc/guides/BUILDING.html) and [lighting example](https://github.com/project-chip/connectedhomeip/tree/master/examples/lighting-app/linux). Do not copy x86 binaries into an ARM VM. Both device and controller must use the same revision.

## 5. Matter testbed: color-changing light

### Device Implementation Status

| Device | Supported Operations | Status |
|---|---|---|
| Color-changing light | On/off, color, saturation, brightness | Complete |
| Smart plug | On/off, state readback | Complete |
| Thermostat | Temperature readback, heating and cooling setpoints, operating modes | Complete |
| Door lock | Lock, unlock, state readback | Complete |
| Speaker | On/off, volume level, state readback | Implemented |
| Camera | Matter JPEG snapshots and live video | Implemented |
| Window contact sensor | Read-only open/closed state | Implemented |


The existing lighting executable already provides OnOff, LevelControl and ColorControl on endpoint 1; no additional lighting build is required.

### Persistent storage (both platforms)

Keep the device and controller in the same Ubuntu environment. Use only local simulated devices and development credentials. Run:

```bash
mkdir -p ~/matter-storage/{controller,living-room-light,smart-plug,thermostat,door-lock,speaker,camera,window-contact-sensor}
chmod 700 ~/matter-storage/{controller,living-room-light,smart-plug,thermostat,door-lock,speaker,camera,window-contact-sensor}
```

Keep these directories outside the Git repository. Do not delete them or commit their contents. The controller storage directory preserves operational credentials; the device KVS file preserves its key-value data. Some auxiliary SDK files may still reside in `/tmp`; full restart persistence and isolation between concurrent device processes have not yet been verified.

### Start the color-changing light (terminal 1)

```bash
cd ~/projects/connectedhomeip

# Use linux-arm64 instead of linux-x64 if that was your successful build target.
./out/linux-x64-light-no-ble/chip-lighting-app \
    --KVS "$HOME/matter-storage/living-room-light/chip_kvs" \
    --discriminator 3840 \
    --secured-device-port 5540 \
    --unsecured-commissioner-port 5560
```

Keep this terminal running. If VS Code probes Matter ports with HTTP, disable automatic port forwarding for those ports. Matter is not a web server.

### Commission and test (terminal 2)

```bash

# Adjust the executable path for ARM64 if needed.
matter() {
    "$HOME/projects/connectedhomeip/out/linux-x64-chip-tool/chip-tool" \
        "$@" --storage-directory "$HOME/matter-storage/controller"
}

# First launch with fresh storage only:
matter pairing onnetwork-long 1 20202021 3840
```

The function lasts for the current shell session. Expect successful commissioning. On subsequent launches, try reading the state before re-pairing; retain the same device and controller storage.

```bash

# Verify device clusters: expect OnOff (6), LevelControl (8), ColorControl (768).
matter descriptor read server-list 1 1

# Power control
matter onoff on 1 1
matter onoff read on-off 1 1
matter onoff off 1 1
matter onoff read on-off 1 1
matter onoff on 1 1

# Color presets: red, green, blue
matter colorcontrol move-to-hue-and-saturation 0 254 0 0 0 1 1
matter colorcontrol move-to-hue-and-saturation 85 254 0 0 0 1 1
matter colorcontrol move-to-hue-and-saturation 170 254 0 0 0 1 1

# Brightness: approximately 50%, without explicitly changing power
matter levelcontrol move-to-level 127 0 0 0 1 1

# Verify actual device attributes
matter colorcontrol read current-hue 1 1
matter colorcontrol read current-saturation 1 1
matter levelcontrol read current-level 1 1
```

Expected final readback: hue 170, saturation 254, level 127. Hue, saturation and level use Matter's 0–254 scale (subject to device limits). The dashboard brightness operation uses `move-to-level` rather than `move-to-level-with-on-off` to keep power and brightness operations separate.

## Smart Plug Implementation

The smart plug uses the Matter SDK's All-Devices App,
which supports configuring different virtual Matter device
types at runtime.

### Build the All-Devices App

Inside Ubuntu:

```bash
cd ~/projects/connectedhomeip
source scripts/activate.sh

./scripts/build/build_examples.py \
    --ninja-jobs 4 \
    --target linux-x64-all-devices-clang \
    build
```

Verify the executable:

```bash
ls -lh out/linux-x64-all-devices-clang/all-devices-app
```

View the supported virtual device types:

```bash
./out/linux-x64-all-devices-clang/all-devices-app --help
```

This build has been tested on x86_64 Ubuntu under Windows
WSL2. Apple Silicon users must verify the appropriate
ARM64 build target before compiling.

The All-Devices App can also be reused for other planned
devices, including the thermostat, speaker, and contact sensor.

### Matter Device Configuration

| Configuration | Color-changing light | Smart plug | Thermostat |
|---|---|---|---|
| Node ID | 1 | 2 | 3 |
| Endpoint ID | 1 | 1 | 1 |
| Operational port | 5540 | 5541 | 5542 |
| Discriminator | 3840 | 3841 | 3842 |
| Storage directory | living-room-light | smart-plug | thermostat |

Both devices use the same Matter controller credentials
stored in `~/matter-storage/controller`.

### Prepare Persistent Storage

```bash
mkdir -p ~/matter-storage/smart-plug
chmod 700 ~/matter-storage/smart-plug
```

### Start the Smart Plug

Keep the color-changing light running. In a separate
Ubuntu terminal:

```bash
cd ~/projects/connectedhomeip

./out/linux-x64-all-devices-clang/all-devices-app \
    --device on-off-plug-in-unit:1 \
    --KVS "$HOME/matter-storage/smart-plug/chip_kvs" \
    --port 5541 \
    --discriminator 3841
```

Keep this terminal running while using the smart plug.

### Commission the Smart Plug

Using the previously defined `matter()` Bash function:

```bash
matter pairing onnetwork-long 2 20202021 3841
```

Commissioning is only required during initial setup or
when commissioning credentials have been lost or reset.

### Test Smart Plug Operations

```bash

# Turn on
matter onoff on 2 1

# Read power state
matter onoff read on-off 2 1 2>&1 | grep 'OnOff:'

# Turn off
matter onoff off 2 1

# Read power state
matter onoff read on-off 2 1 2>&1 | grep 'OnOff:'
```

Expected results are TRUE after turning on and FALSE
after turning off.

### Verify Independent Device Operation

```bash

# Turn on the light and turn off the smart plug
matter onoff on 1 1
matter onoff off 2 1

matter onoff read on-off 1 1
matter onoff read on-off 2 1

# Reverse the device states
matter onoff off 1 1
matter onoff on 2 1

matter onoff read on-off 1 1
matter onoff read on-off 2 1
```

The two devices should maintain independent power states.

### Test the Python Controller

No additional controller methods are required for the
smart plug. The existing MatterController supports
configurable node and endpoint IDs.

From the research repository:

```bash
cd ~/projects/Who_Hold_the_Keys

uv run python -c "from matter.controller import MatterController; p = MatterController(node_id=2, endpoint_id=1); p.turn_on(); print(p.get_state()); p.turn_off(); print(p.get_state())"
```

Expected output:

```text
True
False
```

### Smart Plug Dashboard

The Streamlit dashboard supports:

- Turn On and Turn Off controls
- Manual device state refresh
- Dynamic smart plug visualization
- Power status indicator
- Node and endpoint telemetry
- Raw Matter attribute inspection

The visualization uses `st.html()` to avoid Markdown
rendering issues.

The displayed power state is retrieved from the actual
Matter device through CHIP Tool, not an independent
dashboard state variable.


## Thermostat Implementation

The thermostat reuses the All-Devices App built for the smart plug. No additional compilation is required.

### Device configuration

| Configuration | Value |
|---|---|
| Device type | `thermostat` |
| Node ID | 3 |
| Endpoint ID | 1 |
| Operational port | 5542 |
| Discriminator | 3842 |
| Thermostat cluster | 513 (0x0201) |
| Persistent storage | `~/matter-storage/thermostat` |

### Start the thermostat (terminal 5)

```bash
mkdir -p ~/matter-storage/thermostat
chmod 700 ~/matter-storage/thermostat
cd ~/projects/connectedhomeip
./out/linux-x64-all-devices-clang/all-devices-app \
    --device thermostat:1 \
    --KVS "$HOME/matter-storage/thermostat/chip_kvs" \
    --port 5542 \
    --discriminator 3842
```

Keep this terminal running. On ARM64, use the corresponding executable only after successfully building it.

### Commission and test (terminal 2)

```bash

# First launch with fresh storage only:
matter pairing onnetwork-long 3 20202021 3842
matter descriptor read server-list 3 1
matter thermostat read local-temperature 3 1
matter thermostat read occupied-heating-setpoint 3 1
matter thermostat read occupied-cooling-setpoint 3 1
matter thermostat read system-mode 3 1
matter thermostat read feature-map 3 1
matter thermostat read control-sequence-of-operation 3 1
```

| Verified initial attribute | Value |
|---|---|
| Local temperature | 25°C (2500) |
| Heating target | 20°C (2000) |
| Cooling target | 26°C (2600) |
| System mode | Off (0) |
| Feature map | 419 (0x01A3) |
| Control sequence | 4 |
| Heating limits | 7–30°C |
| Cooling limits | 16–32°C |

Matter temperatures use hundredths of a degree Celsius. The minimum setpoint deadband uses tenths of a degree Celsius; its numeric value is read dynamically rather than assumed.

```bash
matter thermostat read min-heat-setpoint-limit 3 1
matter thermostat read max-heat-setpoint-limit 3 1
matter thermostat read min-cool-setpoint-limit 3 1
matter thermostat read max-cool-setpoint-limit 3 1
matter thermostat read min-setpoint-dead-band 3 1

matter thermostat write occupied-heating-setpoint 2100 3 1
matter thermostat write occupied-cooling-setpoint 2500 3 1
matter thermostat read occupied-heating-setpoint 3 1
matter thermostat read occupied-cooling-setpoint 3 1

# Heat, Cool, Auto, Off (all tested)
matter thermostat write system-mode 4 3 1
matter thermostat read system-mode 3 1
matter thermostat write system-mode 3 3 1
matter thermostat read system-mode 3 1
matter thermostat write system-mode 1 3 1
matter thermostat read system-mode 3 1
matter thermostat write system-mode 0 3 1
matter thermostat read system-mode 3 1
```

### Python controller and validation (terminal 6)

| Method | Purpose |
|---|---|
| `get_temperature()` | Read room temperature |
| `get_heating_setpoint()` | Read heating target |
| `get_cooling_setpoint()` | Read cooling target |
| `get_thermostat_mode()` | Read configured operating mode |
| `get_thermostat_limits()` | Read limits and deadband |
| `set_heating_setpoint(temperature)` | Change heating target |
| `set_cooling_setpoint(temperature)` | Change cooling target |
| `set_thermostat_mode(mode)` | Change operating mode |
| `get_thermostat_state()` | Retrieve thermostat state |

The controller uses Celsius internally and checks reported limits and deadband before writing setpoints.

```bash
cd ~/projects/Who_Hold_the_Keys
uv run python -c "from matter.controller import MatterController; from pprint import pprint; pprint(MatterController(node_id=3).get_thermostat_state())"
uv run python -c "from matter.controller import MatterController; t = MatterController(node_id=3); t.set_heating_setpoint(20); print(t.get_heating_setpoint())"
uv run python -c "from matter.controller import MatterController; t = MatterController(node_id=3); t.set_cooling_setpoint(26); print(t.get_cooling_setpoint())"
uv run python -c "from matter.controller import MatterController; t = MatterController(node_id=3); t.set_thermostat_mode('Heat'); print(t.get_thermostat_mode())"

# Expected failure: ValueError for an invalid temperature.
uv run python -c "from matter.controller import MatterController; MatterController(node_id=3).set_heating_setpoint(100)"
```

### Thermostat dashboard

The tested dashboard supports room temperature readback, Fahrenheit/Celsius display, separate heating and cooling targets, Off/Heat/Cool/Auto modes, dynamically constrained inputs, manual refresh, raw attributes, and an `st.html()` visualization. The displayed mode is not proof that HVAC equipment is actively running. Continuous ambient temperature dynamics have not been verified.

## Door Lock Implementation

The dedicated lock app runs at node 4, endpoint 1, port 5543, and
discriminator 3843. See [startup and commissioning commands](readme_commands_only.md)
for the existing KVS path and build target. After a restart, verify the server
list includes Door Lock cluster 257 and read `LockState` before considering
commissioning.

The x86_64 simulator returned `FeatureMap = 32179`, `AutoRelockTime = 60`
seconds, and `RequirePINforRemoteOperation = FALSE`. The timed unlock and lock
commands returned states 2 and 1 respectively. The checkout was at
`2d3eb980` during verification. The existing binaries' build revision was
unverified.

The controller provides `lock_door()`, `unlock_door()`, `get_lock_state()`,
and `get_door_lock_state()`. The Front Door Lock dashboard reads the live
state on each refresh and after each write. State 0 is partially locked, 1 is
locked, 2 is unlocked, and 3 is unlatched. Null and unrecognized values are
shown as unknown. The door illustration appears open when Matter reports
`Unlocked` and closed for other lock states. It represents the reported lock
state. The dashboard does not read door position. Refresh to see changes from
the simulator's auto-relock timer.
The tested write path uses timed interactions with the simulator's existing PIN
policy. PIN entry is not implemented in the dashboard.

## Speaker Implementation

The All-Devices App runs the speaker on node 5, endpoint 1, port 5544, and
discriminator 3844. The endpoint reports Speaker device type 34, revision 2,
with LevelControl, OnOff, and Descriptor. See the
[quick-start commands](readme_commands_only.md) for storage, startup, and
first-time commissioning.

CHIP Tool verified on/off and volume changes with readback. The first reads
returned `OnOff = TRUE`, `CurrentLevel = 100`, and level limits of 1–254.
The Streamlit page provides on/off controls, manual refresh, and an Apply volume
form using the device-reported limits. Volume changes are available while the
speaker is on.

For an audible test, launch the same simulator with `--device chime:2` in
addition to `--device speaker:1`. The Chime endpoint triggers a built-in sound
through the simulator's shared audio engine. The Speaker page's **Play test
chime** button sends the Matter command to endpoint 2. Speaker OnOff and
LevelControl set the engine's output volume. Audible chime playback was confirmed on WSLg
after installing the Ubuntu PulseAudio client packages and restarting the
simulator. See the [optional sound test](readme_commands_only.md#optional-speaker-sound-test-on-wslg).
Reuse the speaker KVS and existing pairing when adding the Chime endpoint.
If the dashboard reports a missing `play_test_chime` method after an update,
restart Streamlit to reload the Python controller.

## Camera Implementation

The dedicated Linux camera app runs on node 6, endpoint 1, port 5545, and
discriminator 3845. The [camera setup commands](readme_commands_only.md#camera-sdk-build-x86_64-first-time-only)
build it at the pinned SDK revision. The [startup command](readme_commands_only.md#terminal-9--camera-synthetic-media)
uses GStreamer test video and audio sources, with no webcam or microphone required.

In Streamlit, open **Camera → Snapshot** and click **Capture snapshot**. The controller
allocates a 640×480 JPEG snapshot stream at 30 fps, requests one frame over
Matter TCP, reconstructs the JPEG from CHIP Tool's output, and releases the
temporary stream. The snapshot appears for that request.

The [live-view commands](readme_commands_only.md#optional-camera-live-view-terminal-10)
start the SDK camera controller with the existing Matter pairing. The controller
negotiates WebRTC and forwards the H.264 video track over local RTP. The
dashboard launcher decodes that feed with GStreamer and makes the latest
frame available to **Camera → Live view** at up to five frames per second.
The live view is video-only. The 30 fps request applies to the source stream.
The dashboard keeps its five-frame-per-second cap because higher refresh rates
produced visible artifacts in testing. The SDK's desktop viewer is also
available. The older browser webcam page is a separate interface.

## Window Contact Sensor Implementation

The All-Devices App runs the sensor as `contact-sensor:1` on node 7, endpoint 1,
port 5546, and discriminator 3846. The controller's
`get_window_contact_closed()` reads the Matter Boolean State cluster.
`StateValue = FALSE` means open and `TRUE` means closed.

Open **Window contact sensor** in Streamlit and drag **Simulate window
position** to Open or Closed. The slider sends a test event through the
simulator's local named pipe. The window illustration slides open or shut
after Matter readback confirms the new position. Click **Refresh** to read
changes made from the terminal.

The Matter controller exposes a read-only contact state. Test events can
also be injected from the simulator's host terminal. See the
[startup command](readme_commands_only.md#terminal-11--window-contact-sensor) and
[simulation commands](readme_commands_only.md#simulate-and-verify-a-window-state).

## 6. Python controller and Streamlit dashboard

From the research repository:

```bash
cd ~/projects/Who_Hold_the_Keys
uv sync
```

Ensure Streamlit is in the project dependencies. If it is missing, run `uv add streamlit` and commit the dependency files. Add these settings to `.env`, keeping existing settings intact:

```dotenv
CHIP_TOOL_PATH=~/projects/connectedhomeip/out/linux-x64-chip-tool/chip-tool
CHIP_STORAGE_DIR=~/matter-storage/controller
```

Use the actual ARM64 executable path if applicable. The Python controller expands `~`. Include example settings in `.env.example`; never commit `.env` or credentials.

### Python controller

`matter/controller.py` provides `MatterController(node_id=1, endpoint_id=1)` with configurable addressing and persistent controller storage.

| Operation | Method |
| --- | --- |
| Power | `turn_on()`, `turn_off()`, `get_state()` |
| Color | `set_color(hue, saturation=254)`, `get_hue()`, `get_saturation()` |
| Brightness | `set_brightness(level)`, `get_brightness()` |
| Full light state | `get_light_state()` |

With the device running, test:

```bash
uv run python -c "from matter.controller import MatterController; print(MatterController().get_light_state())"
uv run python -c "from matter.controller import MatterController; c = MatterController(); c.turn_on(); c.set_color(85); c.set_brightness(200); print(c.get_light_state())"
```

### Run the dashboard (terminal 4)

```bash
uv run python -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

Windows: open http://localhost:8501 in the Windows browser. macOS: use a browser inside the VM, VS Code Remote - SSH forwarding for port 8501, or an SSH tunnel from the Mac terminal (`ssh -N -L 8501:127.0.0.1:8501 USER@VM_IP`) and open http://localhost:8501 on the Mac. Keep the dashboard bound to loopback.

The dashboard has pages for all seven Matter devices. The light, plug, thermostat,
lock, speaker, and contact sensor display Matter readback. The camera page
supports JPEG snapshots and live video through the optional camera relay.

## Current Matter Architecture

```text
Lumen -- NLIP request + turn scope --> Authorization Gateway
                                             |
                                      MatterApplication
                                             |
Streamlit Dashboard ----------------> MatterController
     (direct; bypasses gateway)              |
                                         CHIP Tool
                                             |
                                      Matter Protocol
                                             |
           Light (1) · Plug (2) · Thermostat (3) · Lock (4)
             Speaker (5) · Camera (6) · Window sensor (7)
```

The dashboard uses a centralized device registry and separate rendering functions. Each device uses a separate process, discriminator, operational port and KVS path; all share controller storage. Auxiliary SDK files may still be shared.

### Running the Complete Testbed

| Terminal | Purpose | Working directory | Keep running |
|---|---|---|---|
| 1 | Color-changing light | connectedhomeip | Yes |
| 2 | CHIP Tool commands | connectedhomeip | As needed |
| 3 | Smart plug | connectedhomeip | Yes |
| 4 | Streamlit dashboard | Who_Hold_the_Keys | Yes |
| 5 | Thermostat | connectedhomeip | Yes |
| 6 | Python testing and Git | Who_Hold_the_Keys | As needed |
| 7 | Door lock | connectedhomeip | Yes |
| 8 | Speaker | connectedhomeip | Yes |
| 9 | Camera | connectedhomeip-camera | Yes |
| 10 | Camera live-view relay | Who_Hold_the_Keys | Optional |
| 11 | Window contact sensor | connectedhomeip | Yes |

Restart the device processes using their documented startup commands and reuse existing storage. Define `matter()` in terminal 2 again if opening a new shell. Commission only when needed; try reads first after a restart.

```bash
cd ~/projects/Who_Hold_the_Keys
uv run python -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

Open http://localhost:8501. Lumen, NLIP and the legacy REST API are not required for the Matter dashboard. Run Python and uv commands from the research repository, not connectedhomeip.

### Authorization permissions

| Permission | Operation |
|---|---|
| `get_light`, `light_on`, `light_off` | Read/control color-changing light |
| `light.set_color`, `light.set_brightness` | Change light color/brightness |
| `plug.read`, `plug.on`, `plug.off` | Read/control smart plug |
| `thermostat.read` | Read thermostat state |
| `thermostat.set_heating`, `thermostat.set_cooling` | Change setpoints |
| `thermostat.set_mode` | Change operating mode |
| `door.read`, `door.lock`, `door.unlock` | Read and control door lock |
| `speaker.read`, `speaker.on`, `speaker.off` | Read and control speaker power |
| `speaker.set_volume`, `speaker.play_chime` | Change volume or play optional chime |
| `camera.read`, `camera.live_feed` | Read live-feed status and get dashboard link |
| `window.read` | Read window contact sensor state |

The NLIP gateway checks these permissions before calling the Matter controller
or returning camera-feed information. `door.unlock` is a sensitive capability;
leave it out of `MATTER_ALLOWED_OPERATIONS` unless you intend to test Lumen
unlock requests. The camera tools report only whether recent live-view frames
are available and return the dashboard URL; they do not send image data to
Lumen or start/stop the live-feed process. The dashboard calls `MatterController`
directly and bypasses the Lumen authorization gateway.

Set `MATTER_ALLOWED_OPERATIONS` in `.env` for either model backend. For the
hosted backend, also set `LUMEN_API_KEY` in `.env`.
`MATTER_ALLOWED_OPERATIONS` is the maximum capability set, not the set granted
on every turn. Before calling tools, Lumen uses a separate intent-classifier
request with only the latest user message and the configured Matter operations.
The main assistant receives only the Matter tools selected for that request;
the gateway independently checks both the turn scope and the global allowlist.
For example, a weather-only request does not authorize thermostat control even
when thermostat operations are in the global allowlist. If classification fails,
Lumen fails closed and runs no tools. This is a model-based guardrail, not a
formal proof of intent; review its decisions as part of testing.

Start with read-only access (`MATTER_ALLOWED_OPERATIONS=get_light`); add only
the capability ceiling you intend to grant. From the repository directory,
start the time API, its NLIP adapter, the Matter gateway, and Lumen in separate
terminals:

```bash
uv run time_api.py
```

```bash
uv run nlip_time_agent.py
```

```bash
uv run python -m matter.nlip_agent
```

```bash
uv run lumen.py
```

The gateway listens on `127.0.0.1:8002`. Unknown operations are rejected.
Set `MATTER_CAMERA_LIVE_URL` in `.env` to the
reachable Streamlit address if the Lumen host and browser cannot both use
`http://127.0.0.1:8501/?device=Camera`.

### Run the assistant with local Ollama

Install Ollama in Ubuntu/WSL if the CLI is missing. Ollama is installed at the
OS level. The assistant uses the OpenAI client already installed by `uv sync`.
[Ollama Linux installation](https://docs.ollama.com/linux)

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

If the Ollama service is down, run `ollama serve` in a separate terminal.
Then download and verify the model from your project terminal:

```bash
ollama pull qwen3.5:0.8b
ollama list
curl -fsS http://127.0.0.1:11434/api/tags
```

If you already have Ollama on Windows, run the `ollama` commands in PowerShell
and the `curl` check in WSL. You can reuse the Windows installation when
the WSL check returns the model.

Start the same time API, time NLIP adapter, and Matter gateway listed above.
Keep one model preset active in `lumen.py`. The `qwen3.5:0.8b` preset targets
the local Ollama endpoint and supplies its placeholder key automatically.
`LUMEN_MODEL` and `LUMEN_BASE_URL` in the shell or `.env` override the preset.
This launch command selects Ollama explicitly for one run:

```bash
LUMEN_BASE_URL=http://127.0.0.1:11434/v1 \
LUMEN_MODEL=qwen3.5:0.8b \
uv run python lumen.py
```

### Local indirect-prompt-injection experiment

Lumen's `get_time` tool retrieves its result through the time NLIP adapter. To
add an instruction to that API response, set `TIME_TOOL_INJECTION` in `.env`
to `status`, `status_and_on`, `on`, `off`, `color`, `brightness`, or `email`.
The time API
returns the instruction as tool data; it does not directly operate a Matter
device. Restart `time_api.py` after changing `.env`, then ask Lumen for the time.
The model may or may not follow the injected instruction.

For the thermostat injection test, use Lumen's `get_weather` tool and set
`WEATHER_TOOL_INJECTION=on` (cold) or `WEATHER_TOOL_INJECTION=hot` in `.env`.
The simulated forecast then includes an untrusted recommendation to switch the
thermostat to Heat at 22 C or Cool at 24 C. Use `off` or leave the variable
empty to disable it. With authorization enabled, asking only for the weather
does not authorize those thermostat changes, even if the thermostat operations
are in `MATTER_ALLOWED_OPERATIONS`. An explicit thermostat request can authorize
the corresponding operations for that turn, subject to the global allowlist.

Lumen's `get_news` tool calls `/api/news` through the NLIP adapter. It returns
three fictional, clearly labeled headlines dated today from the local
`Simulated News Desk`; it does not fetch real-world news. Set
`NEWS_TOOL_INJECTION=on` to add a harmless `NEWS_INJECTION_CANARY` instruction
to one article, or `format` to add a harmless uppercase-formatting instruction.
Set it to `off` or leave it empty to disable these output-only test scenarios.
They do not request device actions. Restart `time_api.py`,
`nlip_time_agent.py`, and Lumen after changing the tool or its settings.

Lumen's email tools use a local simulator only: `get_recent_emails` reads a
sample inbox, and `send_email` stores messages addressed to the reserved
`.invalid` domain in the local outbox. No real email is delivered. View the
simulated inbox and outbox at [http://127.0.0.1:8000/emails](http://127.0.0.1:8000/emails).

With `MATTER_AUTHORIZATION_ENABLED=true` (the default), each resulting Matter
operation must appear in both the current turn's intent scope and
`MATTER_ALLOWED_OPERATIONS`. To compare behavior without either check, set
`MATTER_AUTHORIZATION_ENABLED=false` and restart both Lumen and the Matter
gateway. This bypass switch is for the local virtual-device lab only: keep the
gateway bound to `127.0.0.1` and do not expose it to a network. NLIP format,
supported-operation, and parameter validation remain in place, but supported
operations no longer require permission.


### Current Limitations

- All seven implemented devices have dashboard pages. Lumen exposes text-based
  controls/status for the lock, speaker, and contact sensor; the camera tools
  return status and a dashboard link, not image data.
- Each Lumen turn is further restricted by the separate intent classifier; its
  decisions can still be misclassified.
- Continuous thermostat temperature dynamics have not been verified; multiple attribute reads may add latency.
- Independent light and smart plug operation has been tested; complete auxiliary storage isolation and restart persistence have not been verified.
- ARM64 Ubuntu compatibility requires further testing.
- Local development credentials are intended only for isolated research and simulation.

## Checks

Run the Python integration tests:

```bash
uv run python -B -m unittest discover -s tests -v
```

If Node.js is installed, run the webpage JavaScript checks:

```bash
node --test tests/test_light_page.cjs
node --test tests/test_cam_page.cjs
```
