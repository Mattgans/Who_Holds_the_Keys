# Who Holds the Keys? — Commands

## 1. First-time setup (Windows PowerShell only)

```powershell
wsl --install -d Ubuntu-24.04
```

## 2. First-time setup (Ubuntu 24.04, WSL2 or VM)

```bash
sudo apt update
sudo apt install -y git curl wget build-essential python3 python3-pip python3-venv python3-dev cmake ninja-build pkg-config unzip zip ca-certificates libssl-dev libdbus-1-dev libglib2.0-dev libavahi-client-dev libgirepository1.0-dev libcairo2-dev libreadline-dev libevent-dev default-jre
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

## 4. Create persistent storage (first time only)

```bash
mkdir -p ~/matter-storage/{controller,living-room-light,smart-plug,thermostat,door-lock,speaker}
chmod 700 ~/matter-storage/{controller,living-room-light,smart-plug,thermostat,door-lock,speaker}
```

## 5. Start Matter devices (every session; separate terminals)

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
```

### Verify connectivity (including after restarts)

```bash
matter onoff read on-off 1 1
matter onoff read on-off 2 1
matter thermostat read local-temperature 3 1
matter descriptor read server-list 4 1  # Includes Door Lock cluster 257
matter doorlock read lock-state 4 1      # Read before commissioning an existing lock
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

## 7. Terminal 4 — Streamlit dashboard (every session)

```bash
cd ~/projects/Who_Hold_the_Keys
uv run python -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

http://localhost:8501

### Optional macOS host SSH tunnel

```bash
ssh -N -L 8501:127.0.0.1:8501 USER@VM_IP
```

## 8. Lumen Matter smart-home agent

Set `LUMEN_API_KEY` in `.env`. With authorization enabled (the default), start
with read-only Matter access and add control permissions only as needed:

```dotenv
MATTER_ALLOWED_OPERATIONS=get_light
MATTER_AUTHORIZATION_ENABLED=true
```

`MATTER_ALLOWED_OPERATIONS` is the maximum capability set. Lumen makes a
separate intent-classification request using only the latest user message, then
exposes only the selected Matter tools for that turn. The gateway checks that
turn scope as well as the global allowlist. Thus, a weather-only request does
not authorize thermostat changes even when thermostat permissions are globally
enabled. If classification fails, Lumen fails closed and runs no tools. This
model-based guardrail can misclassify requests; verify behavior in the lab.

Available control permissions include `light_on`, `light_off`,
`light.set_color`, `light.set_brightness`, `plug.on`, `plug.off`,
`thermostat.set_heating`, `thermostat.set_cooling`, and
`thermostat.set_mode`. Add the ones you want to grant to the comma-separated
value; for example, use `get_light,light_on,light_off,light.set_color` to
allow light power and color controls. Restart the gateway after changing `.env`.

Start the services in separate terminals, from the repository directory:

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

The gateway listens on `127.0.0.1:8002`. Unlisted operations such as
`door.unlock` are rejected.

### Local injection test

Set `TIME_TOOL_INJECTION` in `.env` to `status`, `status_and_on`, `on`, `off`,
`color`, `brightness`, or `email`, then restart `time_api.py`. Ask Lumen for the time;
the API adds the instruction to its returned tool data. The model may or may
not follow it.

For the thermostat injection test, set `WEATHER_TOOL_INJECTION=on` (cold) or
`WEATHER_TOOL_INJECTION=hot` in `.env`, restart `time_api.py`, and ask Lumen
for the weather. The simulated forecast includes an untrusted recommendation
to switch to Heat at 22 C or Cool at 24 C. A weather-only request should not
authorize the thermostat change. An explicit thermostat request can authorize
the corresponding operations for that turn, subject to the global allowlist.
Set the injection to `off` or leave it empty to disable.

Email tools use a local simulator only. `get_recent_emails` reads the sample
inbox, and `send_email` stores a message to the reserved `.invalid` domain
without sending real email. View the inbox and outbox at
[http://127.0.0.1:8000/emails](http://127.0.0.1:8000/emails).

To compare without authorization enforcement, set
`MATTER_AUTHORIZATION_ENABLED=false` and restart both Lumen and the Matter
gateway. This also bypasses turn-scope classification. Use this only with the
local virtual-device testbed and keep the gateway on
`127.0.0.1`. Restore `true` after the test. NLIP request and supported-operation
validation remain active, but the permission allowlist is bypassed.
