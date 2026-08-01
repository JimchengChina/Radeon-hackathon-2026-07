"""Project-bound synthetic image and video fixtures for local demos."""

from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image, ImageOps


ASSET_ROOT = Path(__file__).resolve().parents[2] / "assets" / "demo_multimodal"
SCENE_ASSETS = {
    "demo_a": "demo_a-intersection-v1.jpg",
    "demo_b": "demo_b-scene-v1.jpg",
    "demo_c": "demo_c-scene-v1.jpg",
}
FRAME_SIZE = (480, 270)


def scene_asset_path(scenario_id: str) -> Path:
    try:
        path = ASSET_ROOT / SCENE_ASSETS[scenario_id]
    except KeyError as exc:
        raise KeyError(f"Unknown multimodal scenario: {scenario_id}") from exc
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def materialize_video_fixture(
    directory: Path,
    scenario_id: str,
) -> tuple[Path, list[Path]]:
    """Create a short local AVI and its three inspectable keyframes."""

    directory.mkdir(parents=True, exist_ok=True)
    frame_paths = _write_keyframes(directory, scenario_id)
    destination = directory / f"{scenario_id}-dashcam-synthetic.avi"
    frames = [Image.open(path).convert("RGB") for path in frame_paths]
    _write_uncompressed_avi(destination, frames)
    for frame in frames:
        frame.close()
    return destination, frame_paths


def materialize_signal_fixture(directory: Path, scenario_id: str) -> Path:
    """Create a distinct signal-context still from the synthetic scene."""

    directory.mkdir(parents=True, exist_ok=True)
    with Image.open(scene_asset_path(scenario_id)) as source:
        normalized = ImageOps.exif_transpose(source).convert("RGB")
        width, height = normalized.size
        signal_context = normalized.crop(
            (width // 5, 0, width * 4 // 5, height * 3 // 5)
        )
        signal_context = ImageOps.fit(
            signal_context,
            (960, 540),
            method=Image.Resampling.LANCZOS,
        )
    destination = directory / f"{scenario_id}-road-signal-synthetic.jpg"
    signal_context.save(
        destination,
        format="JPEG",
        quality=88,
        optimize=True,
    )
    return destination


def _write_keyframes(directory: Path, scenario_id: str) -> list[Path]:
    with Image.open(scene_asset_path(scenario_id)) as source:
        normalized = ImageOps.exif_transpose(source).convert("RGB")
        stage = ImageOps.fit(
            normalized,
            (560, 315),
            method=Image.Resampling.LANCZOS,
        )

    offsets = (
        ((0, 0), (40, 22), (80, 45))
        if scenario_id != "demo_c"
        else ((80, 45), (40, 22), (0, 0))
    )
    paths: list[Path] = []
    width, height = FRAME_SIZE
    for index, (left, top) in enumerate(offsets, start=1):
        frame = stage.crop((left, top, left + width, top + height))
        path = directory / f"{scenario_id}-frame-{index:02d}.jpg"
        frame.save(path, format="JPEG", quality=88, optimize=True)
        paths.append(path)
    return paths


def _write_uncompressed_avi(destination: Path, frames: list[Image.Image]) -> None:
    if not frames:
        raise ValueError("At least one frame is required.")
    width, height = frames[0].size
    if any(frame.size != (width, height) for frame in frames):
        raise ValueError("Every video frame must use the same dimensions.")

    fps = 2
    expanded = [frame for frame in frames for _ in range(2)]
    row_stride = (width * 3 + 3) & ~3
    frame_size = row_stride * height
    encoded = [_dib_frame(frame, row_stride) for frame in expanded]
    frame_count = len(encoded)
    avih = struct.pack(
        "<14I",
        int(1_000_000 / fps),
        frame_size * fps,
        0,
        0x10,
        frame_count,
        0,
        1,
        frame_size,
        width,
        height,
        0,
        0,
        0,
        0,
    )
    strh = struct.pack(
        "<4s4sIHHIIIIIIIIhhhh",
        b"vids",
        b"DIB ",
        0,
        0,
        0,
        0,
        1,
        fps,
        0,
        frame_count,
        frame_size,
        0xFFFFFFFF,
        0,
        0,
        0,
        width,
        height,
    )
    strf = struct.pack(
        "<IiiHHIIiiII",
        40,
        width,
        height,
        1,
        24,
        0,
        frame_size,
        0,
        0,
        0,
        0,
    )
    strl = _list_chunk(b"strl", _chunk(b"strh", strh) + _chunk(b"strf", strf))
    hdrl = _list_chunk(b"hdrl", _chunk(b"avih", avih) + strl)
    movie_payload = bytearray()
    index_payload = bytearray()
    offset = 4
    for frame in encoded:
        frame_chunk = _chunk(b"00db", frame)
        movie_payload.extend(frame_chunk)
        index_payload.extend(
            struct.pack("<4sIII", b"00db", 0x10, offset, len(frame))
        )
        offset += len(frame_chunk)
    movi = _list_chunk(b"movi", bytes(movie_payload))
    idx1 = _chunk(b"idx1", bytes(index_payload))
    avi_payload = b"AVI " + hdrl + movi + idx1
    destination.write_bytes(
        b"RIFF" + struct.pack("<I", len(avi_payload)) + avi_payload
    )


def _dib_frame(image: Image.Image, row_stride: int) -> bytes:
    width, height = image.size
    pixels = image.load()
    rows: list[bytes] = []
    for y in range(height - 1, -1, -1):
        row = bytearray()
        for x in range(width):
            red, green, blue = pixels[x, y]
            row.extend((blue, green, red))
        row.extend(b"\x00" * (row_stride - width * 3))
        rows.append(bytes(row))
    return b"".join(rows)


def _chunk(kind: bytes, payload: bytes) -> bytes:
    padding = b"\x00" if len(payload) % 2 else b""
    return kind + struct.pack("<I", len(payload)) + payload + padding


def _list_chunk(kind: bytes, payload: bytes) -> bytes:
    return _chunk(b"LIST", kind + payload)
