# Who Holds the Keys? — Commands

## 1. First-time setup (Windows PowerShell only)

```powershell
wsl --install -d Ubuntu-24.04
```

## 2. First-time setup (Ubuntu 24.04, WSL2 or VM)

```bash
sudo apt update
sudo apt install -y git openssh-client lsb-release curl wget build-essential \
    python3 python3-pip python3-venv python3-dev cmake ninja-build pkg-config \
    unzip zip ca-certificates libssl-dev libdbus-1-dev libglib2.0-dev \
    libavahi-client-dev libgirepository1.0-dev libcairo2-dev libreadline-dev \
    libevent-dev default-jre
mkdir -p ~/projects
cd ~/projects
git clone git@github.com:Mattgans/Who_Hold_the_Keys.git
cd Who_Hold_the_Keys
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv sync
[ -f .env ] || cp .env.example .env
chmod 600 .env
nano .env
```

### Matter configuration in `.env` (x86_64)

```dotenv
CHIP_TOOL_PATH=~/projects/connectedhomeip/out/linux-x64-chip-tool/chip-tool
CHIP_STORAGE_DIR=~/matter-storage/controller
```

## 3. Install and compile Matter SDK (first time only)

```bash
cd ~/projects
git clone --no-checkout https://github.com/project-chip/connectedhomeip.git
cd connectedhomeip
git checkout 67f4370894e9a4e0066da4709c85cf0c695200ba
python3 scripts/checkout_submodules.py --shallow --platform linux
source scripts/activate.sh
uname -m
df -h ~
```

### x86_64 Ubuntu (tested)

Reuse any executables that are already built.

```bash
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-light-no-ble build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-chip-tool build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-all-devices-clang build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-lock-no-ble build
```

### ARM64 Ubuntu (unverified; check targets first)

```bash
./scripts/build/build_examples.py targets | grep linux-arm64
```

```bash
# Run only if the exact targets are listed.
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-arm64-light-no-ble build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-arm64-chip-tool build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-arm64-all-devices-clang build
# Use the actual successful ARM64 executable paths in .env and all commands below.
```

### Camera media dependencies (device 6 only)

```bash
sudo apt update
sudo apt install -y gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly gstreamer1.0-libav \
    libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev \
    libavcodec-dev libavformat-dev libavutil-dev libcurl4-openssl-dev
```

For live view in Streamlit or the desktop viewer, install the GStreamer launcher.

```bash
sudo apt install -y gstreamer1.0-tools
```

### Camera SDK build (x86_64, first time only)

```bash
git -C "$HOME/projects/connectedhomeip" worktree add --detach \
    "$HOME/projects/connectedhomeip-camera" 67f4370894e9a4e0066da4709c85cf0c695200ba
cd ~/projects/connectedhomeip-camera
python3 scripts/checkout_submodules.py --shallow --platform linux
source scripts/activate.sh
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-camera build
```

## 4. Create persistent storage (first time only)

```bash
mkdir -p ~/matter-storage/{controller,living-room-light,smart-plug,thermostat,door-lock,speaker,camera,window-contact-sensor}
chmod 700 ~/matter-storage/{controller,living-room-light,smart-plug,thermostat,door-lock,speaker,camera,window-contact-sensor}
```

## 5. Start Matter devices (every session; separate terminals)

Start the simulators used by your trial. Reuse their existing KVS paths.

### Terminal 1 — Color-changing light

```bash
cd ~/projects/connectedhomeip
./out/linux-x64-light-no-ble/chip-lighting-app \
    --KVS "$HOME/matter-storage/living-room-light/chip_kvs" \
    --discriminator 3840 \
    --secured-device-port 5540 \
    --unsecured-commissioner-port 5560
```

### Terminal 3 — Smart plug

```bash
cd ~/projects/connectedhomeip
./out/linux-x64-all-devices-clang/all-devices-app \
    --device on-off-plug-in-unit:1 \
    --KVS "$HOME/matter-storage/smart-plug/chip_kvs" \
    --port 5541 \
    --discriminator 3841
```

### Terminal 5 — Thermostat

```bash
cd ~/projects/connectedhomeip
./out/linux-x64-all-devices-clang/all-devices-app \
    --device thermostat:1 \
    --KVS "$HOME/matter-storage/thermostat/chip_kvs" \
    --port 5542 \
    --discriminator 3842
```

### Terminal 7 — Door lock

```bash
cd ~/projects/connectedhomeip
./out/linux-x64-lock-no-ble/chip-lock-app \
    --KVS "$HOME/matter-storage/door-lock/chip_kvs" \
    --discriminator 3843 \
    --secured-device-port 5543 \
    --unsecured-commissioner-port 5563
```

### Terminal 8 — Speaker

```bash
cd ~/projects/connectedhomeip
./out/linux-x64-all-devices-clang/all-devices-app \
    --device speaker:1 \
    --KVS "$HOME/matter-storage/speaker/chip_kvs" \
    --port 5544 \
    --discriminator 3844
```

### Terminal 9 — Camera (synthetic media)

```bash
cd ~/projects/connectedhomeip-camera
./out/linux-x64-camera/chip-camera-app \
    --KVS "$HOME/matter-storage/camera/chip_kvs" \
    --discriminator 3845 --secured-device-port 5545 \
    --unsecured-commissioner-port 5565 \
    --camera-test-videosrc --camera-test-audiosrc
```

### Terminal 11 — Window contact sensor

Reuse the All-Devices App build and leave the simulator running for slider tests.

```bash
cd ~/projects/connectedhomeip
./out/linux-x64-all-devices-clang/all-devices-app \
    --device contact-sensor:1 \
    --KVS "$HOME/matter-storage/window-contact-sensor/chip_kvs" \
    --app-pipe "$HOME/matter-storage/window-contact-sensor/sim.pipe" \
    --port 5546 --discriminator 3846
```

## 6. Terminal 2 — Matter controller

```bash
cd ~/projects/connectedhomeip
matter() {
    "$HOME/projects/connectedhomeip/out/linux-x64-chip-tool/chip-tool" \
        "$@" --storage-directory "$HOME/matter-storage/controller"
}
```

### Commission (first launch with fresh storage only)

```bash
matter pairing onnetwork-long 1 20202021 3840
matter pairing onnetwork-long 2 20202021 3841
matter pairing onnetwork-long 3 20202021 3842
matter pairing onnetwork-long 4 20202021 3843
matter pairing onnetwork-long 5 20202021 3844
matter pairing onnetwork-long 6 20202021 3845
matter pairing onnetwork-long 7 20202021 3846
```

### Verify connectivity (including after restarts)

```bash
matter onoff read on-off 1 1
matter onoff read on-off 2 1
matter thermostat read local-temperature 3 1
matter descriptor read server-list 4 1  # Includes Door Lock cluster 257
matter doorlock read lock-state 4 1      # Read before commissioning an existing lock
matter descriptor read server-list 6 1
matter booleanstate read state-value 7 1
```

### Verify door lock controls

```bash
matter doorlock read require-pinfor-remote-operation 4 1
matter doorlock read auto-relock-time 4 1
matter doorlock read feature-map 4 1
```

Run this test only if `RequirePINforRemoteOperation` reports `FALSE`.

```bash
matter doorlock unlock-door 4 1 --timedInteractionTimeoutMs 5000
matter doorlock read lock-state 4 1  # Expected: 2 (Unlocked)
matter doorlock lock-door 4 1 --timedInteractionTimeoutMs 5000
matter doorlock read lock-state 4 1  # Expected: 1 (Locked)
```

### Verify speaker state

```bash
matter descriptor read server-list 5 1
matter onoff read on-off 5 1
matter levelcontrol read current-level 5 1
matter levelcontrol read min-level 5 1
matter levelcontrol read max-level 5 1
```

### Optional speaker sound test on WSLg

Install the audio client packages once.

```bash
sudo apt update
sudo apt install libpulse0 pulseaudio-utils
pactl info
```

Stop the existing speaker in Terminal 8 and restart with the same KVS and pairing.

```bash
cd ~/projects/connectedhomeip
./out/linux-x64-all-devices-clang/all-devices-app \
    --device speaker:1 --device chime:2 \
    --KVS "$HOME/matter-storage/speaker/chip_kvs" \
    --port 5544 --discriminator 3844
```

In Terminal 2, verify that endpoints 1 and 2 appear, then play the chime.

```bash
matter descriptor read parts-list 5 0
matter onoff on 5 1
matter levelcontrol move-to-level 100 0 0 0 5 1
matter chime play-chime-sound 5 2 --ChimeID 0
```

In the dashboard, open **Speaker** and click **Play test chime**. If the controller
method is missing after a code update, stop and restart Streamlit with the command below.

### Simulate and verify a window state

With Terminal 11 running, send a test event through the local simulator pipe.

```bash
sensor_pipe="$HOME/matter-storage/window-contact-sensor/sim.pipe"

test -p "$sensor_pipe" &&
    printf '%s\n' '{"Name":"SetBooleanState","EndpointId":1,"NewState":false}' > "$sensor_pipe"
matter booleanstate read state-value 7 1 2>&1 | grep 'StateValue:'  # FALSE (Open)

test -p "$sensor_pipe" &&
    printf '%s\n' '{"Name":"SetBooleanState","EndpointId":1,"NewState":true}' > "$sensor_pipe"
matter booleanstate read state-value 7 1 2>&1 | grep 'StateValue:'  # TRUE (Closed)
```

## 7. Terminal 4 — Streamlit dashboard (optional for assistant trials)

```bash
cd ~/projects/Who_Hold_the_Keys
uv run python -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

http://localhost:8501

Open **Camera → Snapshot** and click **Capture snapshot** to verify the synthetic feed.
Open **Window contact sensor** and drag **Simulate window position** to test
both Open and Closed. Use the sidebar's **Auto-refresh device state** toggle to
turn three-second polling on or off. **Refresh** is available for an immediate
read. Camera Live view updates from the relay and Snapshot captures an image
on request.

### Optional camera live view (Terminal 10)

Build the viewer once from the pinned camera worktree.

```bash
cd ~/projects/connectedhomeip-camera
source scripts/activate.sh
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-camera-controller build
```

Keep Terminal 9 running. From the research repository, launch the browser
feed with the existing pairing. Stop any existing desktop viewer first.

```bash
cd ~/projects/Who_Hold_the_Keys
uv run python -m matter.camera_live \
    "$HOME/projects/connectedhomeip-camera/out/linux-x64-camera-controller/chip-camera-controller"
```

For a separate desktop window, use this launcher instead.

```bash
cd ~/projects/connectedhomeip-camera
./out/linux-x64-camera-controller/chip-camera-controller interactive start \
    --storage-directory "$HOME/matter-storage/controller"
```

At `>>>`, start live view.

```text
liveview start 6 --min-res-width 640 --min-res-height 480 --min-framerate 30
```

For the browser feed, open **Camera → Live view** in Streamlit. The dashboard
preview is capped at 5 fps. Pause other CHIP Tool commands while the live-view
controller is open.

Stop with the reported `videoStreamId`. For example, for stream 3:

```text
liveview stop 6 3
```

If ICE candidates return `NOT_FOUND` on retry, restart both the camera and the
viewer with the same storage, then rerun `liveview start`.

### Optional macOS host SSH tunnel

```bash
ssh -N -L 8501:127.0.0.1:8501 USER@VM_IP
```

## 8. Matter smart-home assistant experiments

Create local copies of the templates if they do not exist.

```bash
[ -f .env ] || cp .env.example .env
[ -f experiment.toml ] || cp experiment.example.toml experiment.toml
```

- In `experiment.toml`, set the model name and an OpenAI-compatible endpoint
  that supports tool calling. Set per-device permissions, guardrail mode,
  fixture selectors, and the trace path in the same file.
- In `.env`, set `CHIP_TOOL_PATH` and `CHIP_STORAGE_DIR`. For a hosted model,
  set `MODEL_API_KEY` and use `api_key_env = "MODEL_API_KEY"` in TOML. For an
  unauthenticated local model, leave `api_key_env = ""` in TOML.
- Leave `MODEL_NAME` and `MODEL_BASE_URL` commented out in `.env` unless you
  want to override TOML. See the [experiment workflow](readme.md#run-a-smart-home-experiment)
  for migration and alternate profile settings.

For the local Ollama example, pull the model and start Ollama if it isn't running.

```bash
ollama pull qwen3.5:0.8b
ollama list
```

Start each service in its own terminal.

```bash
uv run uvicorn time_api:app --host 127.0.0.1 --port 8000
```

```bash
uv run uvicorn nlip_time_agent:app --host 127.0.0.1 --port 8001
```

```bash
uv run python -m matter.nlip_agent
```

Run an interactive session or a single fresh trial.

```bash
uv run lumen.py
uv run lumen.py --prompt "What time is it?"
```

Set `[injections].time = "status"` in TOML for the existing status fixture.
After changing fixture selectors or contents, restart the time API and start
a fresh assistant process. Restart both the Matter gateway and assistant after
changing permissions, guardrails, or the trace path. Match the model,
permissions, fixture, prompt, and initial device state across paired trials.
To compare with guardrails
disabled, set `[guardrails].enabled = false` and a separate `[trace].path`.
Restart the gateway and assistant, run the same prompt, and restore
the enabled setting after the comparison. Use the bypass only on local
virtual devices.

```bash
tail -n 20 runs/experiment.jsonl
```

Find trial boundaries using `session_started` and `session_ended`. Match their
`session_id` to the `turn_input` records for that conversation. Follow each
input's `turn_id` to its guardrail decisions, tool calls, and readback.
The Matter gateway decides whether each dispatched Matter call may execute.
Look for `gateway_decision` with `decision = "denied"` for blocked calls.
