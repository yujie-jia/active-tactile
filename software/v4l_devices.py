"""List Linux capture nodes without starting a camera stream."""
from pathlib import Path
import subprocess


def capture_node(node):
    # Udev also lists metadata-only nodes, which OpenCV cannot capture.
    try:
        result = subprocess.run(
            ["udevadm", "info", "--query=property", f"--name={node}"],
            capture_output=True, text=True, timeout=1, check=True)
        for line in result.stdout.splitlines():
            if line.startswith("ID_V4L_CAPABILITIES="):
                return ":capture:" in line
    except (OSError, subprocess.SubprocessError):
        pass
    # Minimal environments without udev. VIDIOC_QUERYCAP does not start streaming.
    import fcntl
    import struct
    try:
        with node.open("rb", buffering=0) as handle:
            buf = bytearray(104)
            fcntl.ioctl(handle, 0x80685600, buf)
            caps, device_caps = struct.unpack_from("=II", buf, 84)
            if caps & 0x80000000:
                caps = device_caps
            return bool(caps & (0x01 | 0x1000))
    except OSError:
        return False


def preferred_camera(cfg, candidates):
    """Resolve the configured capture node on each refresh, never guess by name."""
    node = f"video{cfg['camera_index']}"
    if cfg.get("camera_by_id"):
        try:
            node = Path(cfg["camera_by_id"]).resolve(strict=True).name
        except (OSError, RuntimeError):
            return None
    return next((item for item in candidates
                 if f"video{item[0]}" == node and item[1] == cfg["camera_name"]), None)


def devices(backend="V4L2"):
    if backend != "V4L2":
        raise ValueError("Linux 相机后端须为 V4L2")
    result = []
    for entry in Path("/sys/class/video4linux").glob("video[0-9]*"):
        node = Path("/dev") / entry.name
        try:
            if not node.is_char_device() or not capture_node(node):
                continue
            name = (entry/"name").read_text(encoding="utf8", errors="replace").strip()
            # Re-check the USB interface as well as the index when opening.
            result.append((int(entry.name[5:]), name, str(entry.resolve(strict=True))))
        except (OSError, ValueError):
            continue  # Unplugged during enumeration.
    return sorted(result)
