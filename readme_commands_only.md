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

```bash
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-light-no-ble build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-chip-tool build
./scripts/build/build_examples.py --ninja-jobs 4 --target linux-x64-all-devices-clang build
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
mkdir -p ~/matter-storage/{controller,living-room-light,smart-plug,thermostat}
chmod 700 ~/matter-storage/{controller,living-room-light,smart-plug,thermostat}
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
```

### Verify connectivity (including after restarts)

```bash
matter onoff read on-off 1 1
matter onoff read on-off 2 1
matter thermostat read local-temperature 3 1
```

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

Set `LUMEN_API_KEY` in `.env`. Start with read-only Matter access and add
control permissions only as needed:

```dotenv
MATTER_ALLOWED_OPERATIONS=get_light
```

In separate terminals, from the repository directory:

```bash
uv run python -m matter.nlip_agent
```

```bash
uv run lumen.py
```

The gateway listens on `127.0.0.1:8002`. Unlisted operations such as
`door.unlock` are rejected.

## 9. Separate legacy REST/NLIP prototype (optional; not required for Matter)

### Install Ollama and model (first time only)

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3.5:0.8b
```

### Ollama terminal (if not already running)

```bash
ollama serve
```

### Device API terminal

```bash
cd ~/projects/Who_Hold_the_Keys
uv run time_api.py
```

### NLIP adapter terminal

```bash
cd ~/projects/Who_Hold_the_Keys
uv run nlip_time_agent.py
```

### Agent terminal

```bash
cd ~/projects/Who_Hold_the_Keys
uv run agent.py
```

http://127.0.0.1:8000/light
