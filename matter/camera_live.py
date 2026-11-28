"""Route the SDK camera controller's decoded live view to the dashboard."""

import argparse
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time


FRAME_PATH = Path.home() / "matter-storage" / "camera" / "dashboard-live" / "latest.jpg"
PREVIEW_FPS = 5
MAX_FRAME_BYTES = 2 * 1024 * 1024


def latest_camera_frame() -> bytes | None:
    try:
        with FRAME_PATH.open("rb") as frame:
            if time.time() - os.fstat(frame.fileno()).st_mtime > 2:
                return None
            return frame.read(MAX_FRAME_BYTES) or None
    except FileNotFoundError:
        return None


def camera_feed_is_active() -> bool:
    try:
        frame_stat = FRAME_PATH.stat(follow_symlinks=False)
    except FileNotFoundError:
        return False
    age = time.time() - frame_stat.st_mtime
    return stat.S_ISREG(frame_stat.st_mode) and 0 <= age <= 2


def relay_frames(gst_launcher: str) -> int:
    # The SDK forwards the WebRTC video track as H.264 RTP on loopback port 5000.
    pipeline = [
        gst_launcher, "-q", "udpsrc", "address=127.0.0.1", "port=5000", "reuse=false",
        "!", "application/x-rtp,media=video,clock-rate=90000,encoding-name=H264,payload=96",
        "!", "rtph264depay", "!", "h264parse", "!", "avdec_h264",
        "!", "videorate", "drop-only=true", "!", f"video/x-raw,framerate={PREVIEW_FPS}/1",
        "!", "videoconvert", "!", "jpegenc", "!", "fdsink", "fd=1", "sync=false",
    ]
    FRAME_PATH.parent.mkdir(mode=0o700, exist_ok=True)
    pending_frame = FRAME_PATH.with_suffix(".tmp")
    pending = bytearray()
    with subprocess.Popen(pipeline, stdout=subprocess.PIPE) as process:
        assert process.stdout is not None
        try:
            while chunk := os.read(process.stdout.fileno(), 65536):
                pending.extend(chunk)
                while (start := pending.find(b"\xff\xd8")) >= 0:
                    end = pending.find(b"\xff\xd9", start + 2)
                    if end < 0:
                        break
                    if end + 2 - start <= MAX_FRAME_BYTES:
                        pending_frame.write_bytes(pending[start:end + 2])
                        pending_frame.replace(FRAME_PATH)
                    del pending[:end + 2]
                if len(pending) > MAX_FRAME_BYTES:
                    del pending[:-1]
            return process.wait()
        finally:
            if process.poll() is None:
                process.terminate()
            pending_frame.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("camera_controller", type=lambda value: Path(value).expanduser().resolve())
    parser.add_argument(
        "--storage-directory", type=Path, default=Path.home() / "matter-storage" / "controller",
    )
    args = parser.parse_args()
    gst_launcher = shutil.which("gst-launch-1.0")
    if gst_launcher is None:
        parser.error("Install gstreamer1.0-tools before starting live view")
    if not os.access(args.camera_controller, os.X_OK) or not args.camera_controller.is_file():
        parser.error(f"Camera controller executable not found: {args.camera_controller}")
    storage = args.storage_directory.expanduser().resolve()
    if not storage.is_dir():
        parser.error(f"Controller storage not found: {storage}")

    # Only this controller process sees the replacement for its desktop video sink.
    with tempfile.TemporaryDirectory(prefix="whtk-camera-") as directory:
        launcher = Path(directory) / "gst-launch-1.0"
        relay = shlex.join([sys.executable, str(Path(__file__).resolve()), "--relay", gst_launcher])
        launcher.write_text(f"#!/bin/sh\nexec {relay}\n")
        launcher.chmod(0o700)
        env = dict(os.environ, PATH=f"{directory}{os.pathsep}{os.environ.get('PATH', '')}")
        return subprocess.run(
            [str(args.camera_controller), "interactive", "start", "--storage-directory", str(storage)],
            env=env, check=False,
        ).returncode


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--relay":
        sys.exit(relay_frames(sys.argv[2]))
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
