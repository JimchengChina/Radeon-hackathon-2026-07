"""Deterministic Golden Demo Case with real local image/video containers."""

from __future__ import annotations

import binascii
import struct
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.demo.business_cases import repair_experience_case_pdfs, seed_experience_case
from app.evidence.workspace import CaseWorkspace
from app.schemas.evidence import (
    EvidenceNode,
    Fact,
    FactStatus,
    SourceRole,
    TimelineEvent,
)

GOLDEN_CASE_ID = "CASE-GOLDEN-DEMO"


def seed_golden_case(
    workspace: CaseWorkspace,
    *,
    case_id: str = GOLDEN_CASE_ID,
) -> str:
    try:
        store = workspace.store(case_id)
        ready = any(
            event["event_type"] == "golden_demo_case_ready"
            for event in store.list_audit_events(case_id)
        )
        repair_experience_case_pdfs(workspace, case_id, "demo_a")
        if ready:
            return case_id
    except KeyError:
        seed_experience_case(
            workspace, "demo_a", case_id=case_id
        )
        store = workspace.store(case_id)

    generated_dir = workspace.case_dir(case_id) / "derived" / "golden_fixture"
    generated_dir.mkdir(parents=True, exist_ok=True)
    frame_paths = _write_frames(generated_dir)
    video_path = _write_video(generated_dir, frame_paths)

    image_source = workspace.ingest_file(
        case_id,
        frame_paths[1],
        role=SourceRole.SCENE_PHOTO,
        original_name="golden-scene-photo.png",
    )
    video_source = workspace.ingest_file(
        case_id,
        video_path,
        role=SourceRole.DASHCAM_VIDEO,
        original_name="golden-dashcam.avi",
    )
    image_node = EvidenceNode(
        node_id=f"NODE-{case_id}-SCENE",
        case_id=case_id,
        source_id=image_source.source_id,
        node_type="image",
        locator={"image_index": 1},
        confidence=1.0,
        extraction_method="synthetic_golden_fixture",
        metadata={
            "synthetic": True,
            "preview_path": str(frame_paths[1].relative_to(workspace.case_dir(case_id))),
        },
    )
    store.add_node(image_node)
    video_nodes: list[EvidenceNode] = []
    for index, frame_path in enumerate(frame_paths):
        node = EvidenceNode(
            node_id=f"NODE-{case_id}-FRAME-{index + 1:02d}",
            case_id=case_id,
            source_id=video_source.source_id,
            node_type="video_keyframe",
            locator={"timestamp_seconds": float(index)},
            confidence=1.0,
            extraction_method="synthetic_golden_fixture",
            metadata={
                "synthetic": True,
                "preview_path": str(
                    frame_path.relative_to(workspace.case_dir(case_id))
                ),
            },
        )
        store.add_node(node)
        video_nodes.append(node)

    extra_facts = (
        (
            f"FACT-{case_id}-TIMELINE-001",
            "合成关键帧显示两轮车辆在碰撞前由画面右侧驶近路口",
            "两轮车辆",
            "碰撞前轨迹",
            "由右侧驶近",
            video_nodes[0].node_id,
        ),
        (
            f"FACT-{case_id}-TIMELINE-002",
            "合成关键帧显示双方车辆在路口区域发生接触",
            "事故",
            "碰撞阶段",
            "路口接触",
            video_nodes[1].node_id,
        ),
        (
            f"FACT-{case_id}-TIMELINE-003",
            "合成关键帧显示碰撞后双方车辆停止",
            "事故",
            "碰撞后状态",
            "车辆停止",
            video_nodes[2].node_id,
        ),
    )
    for fact_id, statement, subject, predicate, value, node_id in extra_facts:
        store.add_fact(
            Fact(
                fact_id=fact_id,
                case_id=case_id,
                statement=statement,
                subject=subject,
                predicate=predicate,
                value=value,
                source_node_ids=(node_id,),
                confidence=0.99,
                status=FactStatus.VERIFIED,
                extraction_method="synthetic_golden_fixture",
                uncertainty="合成 Golden Case，仅用于端到端演示与回归。",
            )
        )
    store.replace_timeline(
        case_id,
        [
            TimelineEvent(
                event_id=f"EVENT-{case_id}-BEFORE",
                case_id=case_id,
                label="碰撞前：两轮车辆驶近路口",
                relative_order=1,
                source_node_ids=(video_nodes[0].node_id,),
                timestamp_seconds=0.0,
                confidence=0.99,
            ),
            TimelineEvent(
                event_id=f"EVENT-{case_id}-IMPACT",
                case_id=case_id,
                label="碰撞时：双方在路口区域接触",
                relative_order=2,
                source_node_ids=(video_nodes[1].node_id, image_node.node_id),
                timestamp_seconds=1.0,
                confidence=0.99,
            ),
            TimelineEvent(
                event_id=f"EVENT-{case_id}-AFTER",
                case_id=case_id,
                label="碰撞后：车辆停止",
                relative_order=3,
                source_node_ids=(video_nodes[2].node_id,),
                timestamp_seconds=2.0,
                confidence=0.99,
            ),
        ],
    )
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    store.audit(
        case_id,
        "case_metadata_saved",
        {
            "case_id": case_id,
            "accident_time": "2026-07-20T08:30:00+08:00",
            "location": "合成路口 · Golden Demo",
            "jurisdiction": "CN",
            "party_role": "insured_driver",
            "manual_delivery_date": "2026-07-28",
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
        },
        "golden_fixture",
    )
    store.audit(
        case_id,
        "golden_demo_case_ready",
        {
            "synthetic": True,
            "video_source_id": video_source.source_id,
            "image_source_id": image_source.source_id,
            "keyframe_node_ids": [item.node_id for item in video_nodes],
            "fact_ids": [item[0] for item in extra_facts],
        },
        "golden_fixture",
    )
    return case_id


def _write_frames(directory: Path) -> list[Path]:
    paths: list[Path] = []
    width, height = 160, 90
    positions = ((118, 48), (82, 48), (64, 51))
    for index, (bike_x, bike_y) in enumerate(positions):
        pixels: list[bytes] = []
        for y in range(height):
            row = bytearray()
            for x in range(width):
                color = (216, 221, 214)
                if 33 <= y <= 63 or (45 <= x <= 73):
                    color = (94, 102, 99)
                if y in {47, 48}:
                    color = (245, 231, 160)
                if 44 <= x <= 63 and 39 <= y <= 52:
                    color = (25, 79, 120)
                if (
                    (x - bike_x) * (x - bike_x)
                    + (y - bike_y) * (y - bike_y)
                    <= 36
                ):
                    color = (199, 93, 62)
                row.extend(color)
            pixels.append(bytes(row))
        path = directory / f"frame_{index + 1:02d}.png"
        _write_png(path, width, height, pixels)
        paths.append(path)
    return paths


def _write_video(directory: Path, frame_paths: list[Path]) -> Path:
    del frame_paths
    destination = directory / "golden_dashcam.avi"
    width, height, fps, frame_count = 160, 90, 2, 6
    row_stride = (width * 3 + 3) & ~3
    frame_size = row_stride * height
    positions = (118, 118, 82, 82, 64, 64)
    frames = [
        _avi_frame(width, height, row_stride, bike_x)
        for bike_x in positions
    ]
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
    for frame in frames:
        frame_chunk = _chunk(b"00db", frame)
        movie_payload.extend(frame_chunk)
        index_payload.extend(
            struct.pack("<4sIII", b"00db", 0x10, offset, len(frame))
        )
        offset += len(frame_chunk)
    movi = _list_chunk(b"movi", bytes(movie_payload))
    idx1 = _chunk(b"idx1", bytes(index_payload))
    avi_payload = b"AVI " + hdrl + movi + idx1
    destination.write_bytes(b"RIFF" + struct.pack("<I", len(avi_payload)) + avi_payload)
    return destination


def _write_png(
    path: Path, width: int, height: int, rows: list[bytes]
) -> None:
    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    payload = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(raw, 9))
        + _png_chunk(b"IEND", b"")
    )
    path.write_bytes(payload)


def _png_chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", binascii.crc32(kind + payload) & 0xFFFFFFFF)
    )


def _avi_frame(
    width: int, height: int, row_stride: int, bike_x: int
) -> bytes:
    rows: list[bytes] = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            rgb = (216, 221, 214)
            if 33 <= y <= 63 or 45 <= x <= 73:
                rgb = (94, 102, 99)
            if y in {47, 48}:
                rgb = (245, 231, 160)
            if 44 <= x <= 63 and 39 <= y <= 52:
                rgb = (25, 79, 120)
            if (x - bike_x) ** 2 + (y - 48) ** 2 <= 36:
                rgb = (199, 93, 62)
            row.extend((rgb[2], rgb[1], rgb[0]))
        row.extend(b"\x00" * (row_stride - width * 3))
        rows.append(bytes(row))
    return b"".join(reversed(rows))


def _chunk(kind: bytes, payload: bytes) -> bytes:
    padding = b"\x00" if len(payload) % 2 else b""
    return kind + struct.pack("<I", len(payload)) + payload + padding


def _list_chunk(kind: bytes, payload: bytes) -> bytes:
    return _chunk(b"LIST", kind + payload)
