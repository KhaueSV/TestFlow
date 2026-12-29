"""Read well-formed capture paths and verify published metadata."""

from hashlib import sha256

from .records import SCREENSHOT

MAX_BYTES = 16 * 1024 * 1024


def read_capture(folder, name):
    if not name or not SCREENSHOT.fullmatch(name):
        return None
    try:
        path = (folder / name).resolve(strict=True)
        if path.parent != folder.resolve() or not path.is_file():
            return None
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    except OSError:
        return None
    return data if len(data) <= MAX_BYTES and data.startswith(b"\x89PNG\r\n\x1a\n") else None


def capture_metadata(data, node_id):
    return {"sha256": sha256(data).hexdigest(), "size": len(data), "mime": "image/png",
            "input_sha256": sha256(node_id.encode("utf-8")).hexdigest()}


def verified_capture(folder, case):
    data = read_capture(folder, case["screenshot"])
    metadata = case.get("evidence")
    if data is None or metadata and capture_metadata(data, case["node_id"]) != metadata:
        return None
    return data
